"""The file set: every file is a Blob with its path, bytes, kind, and syntax tree.

Read either from the working tree or from the git index. The index is what a
pre-commit check must measure, because that is the commit being made. A Blob is
classified and parsed once here, and every check downstream reads the kind and the
tree rather than deciding them again. Data is classified and read but not parsed, since
no check looks inside it and parsing a measurement file would cost seconds for nothing;
a file over 2 MB or holding a NUL byte is data whatever the policy says, and the budget
names it, so nothing leaves the count unseen.

Every path list in the policy uses one pattern language: a bare name matches at any
depth, a pattern with a slash or a wildcard is matched against the whole path, and a
leading slash anchors it to the repository root.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from fnmatch import fnmatch
from pathlib import Path

from tree_sitter import Tree

from . import lang

BINARY = b"\x00"
MAX_BYTES = 2_000_000
GIT_DEADLINE = 120


class Kind(StrEnum):
    CODE = "code"
    TEST = "test"
    DOC = "doc"
    GENERATED = "generated"
    OPTIMIZATION = "optimization"
    DATA = "data"


@dataclass(frozen=True)
class Blob:
    path: str
    data: bytes
    kind: Kind
    language: str | None
    tree: Tree | None


def git(root: Path, *args: str, stdin: str = "") -> str:
    out = subprocess.run(
        ["git", "-C", str(root), *args],
        input=stdin.encode(),
        capture_output=True,
        check=True,
        timeout=GIT_DEADLINE,
    )
    return out.stdout.decode("utf-8", "replace")


def git_search(root: Path, *args: str) -> str | None:
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, timeout=GIT_DEADLINE
    )
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def repo_root(start: Path | None = None) -> Path:
    here = start or Path.cwd()
    return Path(git(here, "rev-parse", "--show-toplevel").strip())


def git_dir(root: Path) -> Path:
    found = Path(git(root, "rev-parse", "--git-dir").strip())
    return found if found.is_absolute() else root / found


def directory(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


def matches(path: str, patterns: list[str]) -> bool:
    parts = path.split("/")
    for pattern in patterns:
        if pattern.startswith("/"):
            anchored = pattern[1:].rstrip("/")
            if fnmatch(path, anchored) or fnmatch(path, f"{anchored}/*"):
                return True
        elif "/" in pattern or "*" in pattern or "?" in pattern:
            if fnmatch(path, pattern) or fnmatch(path, f"{pattern.rstrip('/')}/*"):
                return True
        elif pattern in parts:
            return True
    return False


def included(path: str, patterns: list[str]) -> bool:
    if not patterns or patterns == ["."]:
        return True
    return matches(path, patterns)


def kind(path: str, policy) -> Kind:
    if matches(path, policy.data):
        return Kind.DATA
    if matches(path, policy.tests):
        return Kind.TEST
    if matches(path, policy.docs):
        return Kind.DOC
    if matches(path, policy.generated):
        return Kind.GENERATED
    if matches(path, policy.optimization):
        return Kind.OPTIMIZATION
    return Kind.CODE


def blob(path: str, data: bytes, policy) -> Blob:
    what = kind(path, policy)
    if what is Kind.DATA or len(data) > MAX_BYTES or BINARY in data[:4096]:
        return Blob(path, data, Kind.DATA, lang.language_of(path), None)
    tree, language = lang.parse(path, data)
    return Blob(path, data, what, language, tree)


def worktree_paths(root: Path) -> list[str]:
    listing = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return [
        path
        for path in filter(None, listing.split("\0"))
        if (root / path).is_file() and not (root / path).is_symlink()
    ]


def worktree(root: Path) -> Iterator[tuple[str, bytes]]:
    for path in worktree_paths(root):
        yield path, (root / path).read_bytes()


def index_entries(root: Path) -> list[tuple[str, str]]:
    """Every regular file in the index as (path, blob sha)."""
    listing = git(root, "ls-files", "--stage", "-z")
    entries = []
    for line in filter(None, listing.split("\0")):
        meta, path = line.split("\t", 1)
        mode, sha, _stage = meta.split()
        if mode in {"160000", "120000"}:
            continue
        entries.append((path, sha))
    return entries


def digests(root: Path, paths: list[str]) -> dict[str, str]:
    """Blob sha of each path as it is in the working tree, for the ones that exist."""
    present = [path for path in paths if (root / path).is_file()]
    if not present:
        return {}
    shas = git(root, "hash-object", "--stdin-paths", stdin="\n".join(present) + "\n").split()
    return dict(zip(present, shas, strict=True))


def index(root: Path) -> Iterator[tuple[str, bytes]]:
    entries = index_entries(root)
    if not entries:
        return

    process = subprocess.Popen(
        ["git", "-C", str(root), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    assert process.stdin and process.stdout
    try:
        for path, sha in entries:
            process.stdin.write(f"{sha}\n".encode())
            process.stdin.flush()
            header = process.stdout.readline().decode().split()
            if len(header) != 3:
                raise RuntimeError(f"index entry {path} ({sha}) has no object: {header}")
            size = int(header[2])
            data = process.stdout.read(size)
            process.stdout.read(1)
            yield path, data
    finally:
        process.stdin.close()
        process.stdout.close()
        process.wait(timeout=GIT_DEADLINE)


def name_status(listing: str) -> list[tuple[str, str]]:
    """(status, path) pairs from `git diff --name-status -z`; a rename reports its
    new name."""
    fields = [part for part in listing.split("\0") if part]
    out = []
    index = 0
    while index < len(fields) - 1:
        status = fields[index]
        if status.startswith("R"):
            out.append((status, fields[index + 2]))
            index += 3
            continue
        out.append((status, fields[index + 1]))
        index += 2
    return out


def staged_paths(root: Path) -> set[str]:
    listing = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    return set(filter(None, listing.split("\0")))


def listing(root: Path, staged: bool) -> list[str]:
    """Every path the repository has, from the index or the working tree, before the
    policy narrows it: existence is a fact about the tree, not about the blob set."""
    return [path for path, _sha in index_entries(root)] if staged else worktree_paths(root)


def tracked(root: Path) -> set[str]:
    """Every path in HEAD, or nothing before the first commit."""
    listing = git_search(root, "ls-tree", "-r", "--name-only", "-z", "HEAD") or ""
    return set(filter(None, listing.split("\0")))


def hidden_documents(policy) -> list[Blob]:
    """In stealth, the guide, the design and the decisions live beside the policy under
    the git directory. They are read from disk, since no git listing names them."""
    if policy.stealth is None:
        return []
    return [
        blob(os.path.relpath(path, policy.root), path.read_bytes(), policy)
        for path in sorted(policy.stealth.rglob("*.md"))
    ]


def collect(root: Path, policy, staged: bool) -> list[Blob]:
    files = index(root) if staged else worktree(root)
    out = []
    for path, data in files:
        if matches(path, policy.exclude) or not included(path, policy.include):
            continue
        out.append(blob(path, data, policy))
    return [*out, *hidden_documents(policy)]
