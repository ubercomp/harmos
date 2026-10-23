"""One concept, two sources: a file set is (path, bytes) pairs.

Reads either the working tree or the git index. The index is what a pre-commit check
must measure, because that is the commit being made.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

BINARY = b"\x00"
MAX_BYTES = 2_000_000


@dataclass(frozen=True)
class Blob:
    path: str
    data: bytes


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


def worktree(root: Path) -> Iterator[Blob]:
    listing = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for path in filter(None, listing.split("\0")):
        full = root / path
        if not full.is_file() or full.is_symlink():
            continue
        if full.stat().st_size > MAX_BYTES:
            continue
        yield Blob(path, full.read_bytes())


def index(root: Path) -> Iterator[Blob]:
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
                yield Blob(path, data)
    finally:
        process.stdin.close()
        process.stdout.close()
        process.wait()


def staged_paths(root: Path) -> set[str]:
    listing = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    return set(filter(None, listing.split("\0")))


def collect(root: Path, cfg, staged: bool) -> list[Blob]:
    source = index(root) if staged else worktree(root)
    out = []
    for blob in source:
        if matches(blob.path, cfg.exclude) or not included(blob.path, cfg.include):
            continue
        if BINARY in blob.data[:4096]:
            continue
        out.append(blob)
    return out
