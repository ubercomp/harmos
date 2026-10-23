"""The file set: every file is a Blob with its path, bytes, kind, and syntax tree.

Read either from the working tree or from the git index. The index is what a
pre-commit check must measure, because that is the commit being made. A Blob is
classified and parsed once here, and every check downstream reads the kind and the
tree rather than deciding them again.
"""

from __future__ import annotations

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


class Kind(StrEnum):
    CODE = "code"
    TEST = "test"
    DOC = "doc"
    GENERATED = "generated"
    OPTIMIZATION = "optimization"


@dataclass(frozen=True)
class Blob:
    path: str
    data: bytes
    kind: Kind
    language: str | None
    tree: Tree | None


def git(root: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        check=True,
    )
    return out.stdout.decode("utf-8", "replace")


def repo_root(start: Path | None = None) -> Path:
    here = start or Path.cwd()
    return Path(git(here, "rev-parse", "--show-toplevel").strip())


def matches(path: str, patterns: list[str]) -> bool:
    parts = path.split("/")
    for pattern in patterns:
        if "/" in pattern or "*" in pattern or "?" in pattern:
            if fnmatch(path, pattern) or fnmatch(path, f"{pattern.rstrip('/')}/*"):
                return True
        elif pattern in parts:
            return True
    return False


def included(path: str, patterns: list[str]) -> bool:
    if not patterns or patterns == ["."]:
        return True
    return matches(path, patterns)


def kind(path: str, cfg) -> Kind:
    if matches(path, cfg.tests):
        return Kind.TEST
    if matches(path, cfg.docs):
        return Kind.DOC
    if matches(path, cfg.generated):
        return Kind.GENERATED
    if matches(path, cfg.optimization):
        return Kind.OPTIMIZATION
    return Kind.CODE


def blob(path: str, data: bytes, cfg) -> Blob:
    tree, language = lang.parse(path, data)
    return Blob(path, data, kind(path, cfg), language, tree)


def worktree(root: Path) -> Iterator[tuple[str, bytes]]:
    listing = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for path in filter(None, listing.split("\0")):
        full = root / path
        if not full.is_file() or full.is_symlink():
            continue
        if full.stat().st_size > MAX_BYTES:
            continue
        yield path, full.read_bytes()


def index(root: Path) -> Iterator[tuple[str, bytes]]:
    listing = git(root, "ls-files", "--stage", "-z")
    entries = []
    for line in filter(None, listing.split("\0")):
        meta, path = line.split("\t", 1)
        mode, sha, _stage = meta.split()
        if mode in {"160000", "120000"}:
            continue
        entries.append((path, sha))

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
            if len(header) < 3:
                continue
            size = int(header[2])
            data = process.stdout.read(size)
            process.stdout.read(1)
            if size <= MAX_BYTES:
                yield path, data
    finally:
        process.stdin.close()
        process.stdout.close()
        process.wait()


def staged_paths(root: Path) -> set[str]:
    listing = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    return set(filter(None, listing.split("\0")))


def collect(root: Path, cfg, staged: bool) -> list[Blob]:
    files = index(root) if staged else worktree(root)
    out = []
    for path, data in files:
        if matches(path, cfg.exclude) or not included(path, cfg.include):
            continue
        if BINARY in data[:4096]:
            continue
        out.append(blob(path, data, cfg))
    return out
