"""The reading order, and the four things about it a machine can actually settle.

Whether the guide's prose is *true* is not checkable. These are:

- resolution: every path it names exists, which `links` covers generally
- coverage: every counted file is either in the reading order or declared exempt
- order: nothing is read before something it depends on
- co-change: adding or removing a file obliges the same commit to touch the guide

The third is the interesting one. It is Steele's constraint, that a thing is defined
in terms of what the reader already has, applied to a dependency graph.
"""

from __future__ import annotations

import re

from . import lang
from .config import governed
from .report import Finding, Result
from .source import Blob, Kind, git, matches

PURPOSE = (
    "a system with no stated reading order is understood by whoever has already read "
    "it, which is a dependence rather than a document"
)

KINDS = frozenset({Kind.CODE, Kind.OPTIMIZATION})

SUFFIXES = ("", ".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", "/index.ts", "/__init__.py")

IMPORT_TYPES = frozenset(
    {
        "import_statement",
        "import_from_statement",
        "import_declaration",
        "use_declaration",
    }
)

RELATIVE_PY = re.compile(r"^\s*from\s+(\.+)([A-Za-z0-9_.]*)\s+import\s+(.*)$", re.DOTALL)
RELATIVE_JS = re.compile(r"""['"](\.{1,2}/[^'"]*)['"]""")


def _normalize(parts: list[str]) -> str:
    out: list[str] = []
    for part in parts:
        if part in {"", "."}:
            continue
        if part == "..":
            if out:
                out.pop()
            continue
        out.append(part)
    return "/".join(out)


def _python(text: str, directory: str) -> set[str]:
    found = RELATIVE_PY.match(text)
    if not found:
        return set()
    dots, module, names = found.groups()
    base = directory.split("/") if directory else []
    for _ in range(len(dots) - 1):
        if base:
            base.pop()
    if module:
        return {_normalize([*base, *module.split(".")])}
    items = re.sub(r"[()]", " ", names).split(",")
    return {_normalize([*base, item.split()[0]]) for item in items if item.strip()}


def _javascript(text: str, directory: str) -> set[str]:
    return {
        _normalize([*directory.split("/"), *target.split("/")])
        for target in RELATIVE_JS.findall(text)
    }


def import_targets(blob: Blob) -> set[str]:
    """Repo-relative stems this file imports from inside the repository.

    Covers the toolchains the rules mandate, Python and TypeScript, and only
    relative imports, which are the ones a reading order depends on.
    """
    if blob.tree is None or blob.language is None:
        return set()
    directory = blob.path.rsplit("/", 1)[0] if "/" in blob.path else ""

    out: set[str] = set()
    for node in lang.walk(blob.tree.root_node):
        if node.type not in IMPORT_TYPES:
            continue
        text = blob.data[node.start_byte : node.end_byte].decode("utf-8", "replace")
        if blob.language == "python":
            out |= _python(text, directory)
        elif blob.language in {"typescript", "tsx", "javascript"}:
            out |= _javascript(text, directory)
    return {stem for stem in out if stem}


def positions(text: str, paths: list[str]) -> dict[str, int]:
    """Where each path is first named in the guide. Exact match, so no path shape is
    missed and no prose is mistaken for a reference."""
    found = {}
    for path in paths:
        at = text.find(path)
        if at >= 0:
            found[path] = at
    return found


def counted(cfg, blobs: list[Blob]) -> list[Blob]:
    """Every code blob the guide must name. The policy file and the hook directory are
    exempt by construction, since the amendments step lists them instead."""
    exempt = [*governed(cfg), *cfg.guide_exempt]
    return [blob for blob in blobs if blob.kind in KINDS and not matches(blob.path, exempt)]


def resolve(stem: str, present: set[str]) -> str | None:
    for suffix in SUFFIXES:
        candidate = f"{stem}{suffix}"
        if candidate in present:
            return candidate
    return None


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


def run(cfg, blobs: list[Blob], staged: bool = False) -> Result:
    by_path = {blob.path: blob for blob in blobs}
    guide = by_path.get(cfg.guide)
    inside = counted(cfg, blobs)
    if guide is None and not inside:
        return Result(
            name="guide",
            purpose=PURPOSE,
            ok=True,
            headline="no counted file, so no reading order is due",
        )
    if guide is None:
        return Result(
            name="guide",
            purpose=PURPOSE,
            ok=False,
            headline=f"{cfg.guide} is missing",
            findings=[
                Finding(
                    where=cfg.guide,
                    what="no reading order for this system",
                    kind="missing",
                )
            ],
            advice="write it: what to read first, in what order, and what each part guarantees",
        )

    text = guide.data.decode("utf-8", "replace")
    present = set(by_path)
    position = positions(text, [blob.path for blob in inside])
    findings: list[Finding] = []

    for blob in inside:
        if blob.path not in position:
            findings.append(
                Finding(
                    where=blob.path,
                    what="not in the reading order",
                    kind="uncovered",
                )
            )

    for blob in inside:
        here = position.get(blob.path)
        if here is None:
            continue
        for stem in import_targets(blob):
            target = resolve(stem, present)
            if target is None or target == blob.path:
                continue
            there = position.get(target)
            if there is not None and there > here:
                findings.append(
                    Finding(
                        where=blob.path,
                        what=f"is read before {target}, which it depends on",
                        kind="out-of-order",
                    )
                )

    if staged and cfg.stealth is None:
        entries = name_status(git(cfg.root, "diff", "--cached", "--name-status", "-z"))
        touched = {path for _status, path in entries}
        structural = [
            path
            for status, path in entries
            if status[0] in {"A", "D", "R"} and (path in present or not path.startswith("docs/"))
        ]
        if structural and cfg.guide not in touched:
            findings.append(
                Finding(
                    where=cfg.guide,
                    what=f"{len(structural)} file(s) added or removed without touching the guide",
                    detail="\n".join(structural[:8]),
                    kind="stale",
                )
            )

    kinds = {finding.kind for finding in findings}
    return Result(
        name="guide",
        purpose=PURPOSE,
        ok=not findings,
        headline=(
            f"{len(position)} file(s) in order, all covered"
            if not findings
            else ", ".join(sorted(kinds))
        ),
        findings=findings,
        table=[("covered", f"{len(position)} / {len(inside)}")],
        advice=(
            "add the file to the reading order, move it after what it depends on, or "
            "list it under guide.exempt with a reason in the commit message"
        ),
    )
