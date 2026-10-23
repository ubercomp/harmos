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

from . import lang
from .report import Finding, Result
from .source import Blob, git, matches

PURPOSE = (
    "a system with no stated reading order is understood by whoever has already read "
    "it, which is a dependence rather than a document"
)

SUFFIXES = ("", ".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", "/index.ts", "/__init__.py")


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
    return [
        blob
        for blob in blobs
        if not matches(blob.path, cfg.tests)
        and not matches(blob.path, cfg.generated)
        and not matches(blob.path, cfg.docs)
        and not matches(blob.path, cfg.guide_exempt)
    ]


def resolve(stem: str, present: set[str]) -> str | None:
    for suffix in SUFFIXES:
        candidate = f"{stem}{suffix}"
        if candidate in present:
            return candidate
    return None


def structural_changes(cfg) -> list[str]:
    listing = git(cfg.root, "diff", "--cached", "--name-status", "-z")
    fields = [part for part in listing.split("\0") if part]
    out = []
    index = 0
    while index < len(fields) - 1:
        status = fields[index]
        path = fields[index + 1]
        step = 3 if status.startswith("R") else 2
        if status[0] in {"A", "D", "R"}:
            out.append(path)
        index += step
    return out


def run(cfg, blobs: list[Blob], staged: bool = False) -> Result:
    by_path = {blob.path: blob for blob in blobs}
    guide = by_path.get(cfg.guide)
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
            advice=(
                "write it: what to read first, in what order, and what each part "
                "guarantees. Invoke the describe skill"
            ),
        )

    text = guide.data.decode("utf-8", "replace")
    present = set(by_path)
    inside = counted(cfg, blobs)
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
        for stem in lang.import_targets(blob.path, blob.data):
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

    if staged:
        changed = structural_changes(cfg)
        structural = [p for p in changed if p in present or not p.startswith("docs/")]
        if structural and cfg.guide not in changed:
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
