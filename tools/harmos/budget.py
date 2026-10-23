"""Lines of meaning against the budget.

Meaning is a line with content that is not a comment, measured from the syntax tree
so that a comment is a comment in every language. Optimizations are counted in their
own column, because the system must run with them off.
"""

from __future__ import annotations

from collections import Counter

from . import lang
from .report import Finding, Result
from .source import Blob, matches

PURPOSE = (
    "a system over the budget cannot be held whole, and a system nobody holds whole "
    "accretes duplicates"
)


def comment_mask(tree, size: int) -> bytearray:
    mask = bytearray(size)
    if tree is None:
        return mask
    for node in lang.walk(tree.root_node):
        if lang.is_comment(node):
            start = min(node.start_byte, size)
            end = min(node.end_byte, size)
            mask[start:end] = b"\x01" * (end - start)
    return mask


def measure(blob: Blob) -> tuple[int, int, str]:
    tree, language = lang.parse(blob.path, blob.data)
    mask = comment_mask(tree, len(blob.data))

    meaning = 0
    comments = 0
    offset = 0
    for line in blob.data.split(b"\n"):
        end = offset + len(line)
        visible = bytes(
            byte for position, byte in enumerate(line, start=offset) if not mask[position]
        )
        if visible.strip():
            meaning += 1
        elif line.strip():
            comments += 1
        offset = end + 1

    return meaning, comments, language or "other"


def run(cfg, blobs: list[Blob]) -> Result:
    per_language: Counter[str] = Counter()
    optimization = 0
    tests = 0
    docs = 0
    counted = 0

    for blob in blobs:
        meaning, _comments, language = measure(blob)
        if matches(blob.path, cfg.tests):
            tests += meaning
            continue
        if matches(blob.path, cfg.docs):
            docs += meaning
            counted += meaning
            per_language["documentation"] += meaning
            continue
        if matches(blob.path, cfg.generated):
            continue
        if matches(blob.path, cfg.optimization):
            optimization += meaning
            continue
        per_language[language] += meaning
        counted += meaning

    headroom = cfg.lines - counted
    over_main = counted > cfg.lines
    over_opt = optimization > cfg.optimization_lines
    ok = not (over_main or over_opt)

    table = [(name, str(count)) for name, count in per_language.most_common()]
    table.append(("--- meaning", f"{counted} / {cfg.lines}"))
    if optimization or cfg.optimization:
        table.append(("--- optimization", f"{optimization} / {cfg.optimization_lines}"))
    if docs:
        table.append(("--- of which documentation", str(docs)))
    if tests:
        table.append(("--- tests (uncounted)", str(tests)))

    findings = []
    if over_main:
        findings.append(
            Finding(
                where="budget",
                what=f"{counted - cfg.lines} lines of meaning over the limit",
                kind="over",
            )
        )
    if over_opt:
        findings.append(
            Finding(
                where="optimization",
                what=f"{optimization - cfg.optimization_lines} lines over the limit",
                kind="over",
            )
        )

    headline = (
        f"{counted} lines of meaning, {headroom} left"
        if ok
        else f"{counted} lines of meaning, budget {cfg.lines}"
    )

    return Result(
        name="budget",
        purpose=PURPOSE,
        ok=ok,
        headline=headline,
        findings=findings,
        table=table,
        advice=(
            "name the concept several places are circling and write it once, delete a "
            "feature, or remove a layer. Raise the number only in a commit that says "
            "what was tried"
        ),
    )
