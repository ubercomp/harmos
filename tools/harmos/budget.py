"""Lines of meaning against the budget.

Meaning is a line with content that is not a comment and not a test, measured from the
syntax tree so that a comment is a comment and a test is a test in every language. A
test file is one the policy's patterns name; a test inside a source file is found from
the tree, wherever it sits. Both are shown and neither consumes the budget.
Optimizations are counted in their own column, because the system must run with them
off. Generated code and data are shown and consume nothing.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from . import lang
from .report import Finding, Result
from .source import Blob, Kind

PURPOSE = (
    "a system over the budget cannot be held whole, and a system nobody holds whole "
    "accretes duplicates"
)


@dataclass(frozen=True)
class Count:
    meaning: int
    comments: int
    tests: int
    language: str


def mask(ranges, size: int) -> bytearray:
    out = bytearray(size)
    for start, end in ranges:
        start, end = min(start, size), min(end, size)
        out[start:end] = b"\x01" * (end - start)
    return out


def measure(blob: Blob) -> Count:
    size = len(blob.data)
    if blob.tree is None:
        comment = tests = bytearray(size)
    else:
        nodes = list(lang.outermost(blob.tree.root_node, lang.is_comment))
        comment = mask(((n.start_byte, n.end_byte) for n in nodes), size)
        tests = mask(lang.inline_tests(blob.tree, blob.language), size)

    meaning = comments = inline = 0
    offset = 0
    for line in blob.data.split(b"\n"):
        visible = [
            position
            for position, byte in enumerate(line, start=offset)
            if not comment[position] and not chr(byte).isspace()
        ]
        if not visible:
            comments += bool(line.strip())
        elif all(tests[position] for position in visible):
            inline += 1
        else:
            meaning += 1
        offset += len(line) + 1

    return Count(meaning, comments, inline, blob.language or "other")


def run(cfg, blobs: list[Blob]) -> Result:
    per_language: Counter[str] = Counter()
    optimization = 0
    by_path = 0
    inline = 0
    generated = data = 0
    docs = 0
    counted = 0

    for blob in blobs:
        count = measure(blob)
        if blob.kind is Kind.TEST:
            by_path += count.meaning + count.tests
        elif blob.kind is Kind.DOC:
            docs += count.meaning
            counted += count.meaning
            per_language["documentation"] += count.meaning
        elif blob.kind is Kind.OPTIMIZATION:
            optimization += count.meaning
            inline += count.tests
        elif blob.kind is Kind.CODE:
            per_language[count.language] += count.meaning
            counted += count.meaning
            inline += count.tests
        elif blob.kind is Kind.GENERATED:
            generated += count.meaning
        elif blob.kind is Kind.DATA:
            data += count.meaning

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
    if by_path:
        table.append(("--- tests by path (uncounted)", str(by_path)))
    if inline:
        table.append(("--- tests inline (uncounted)", str(inline)))
    if generated:
        table.append(("--- generated (uncounted)", str(generated)))
    if data:
        table.append(("--- data (uncounted)", str(data)))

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
