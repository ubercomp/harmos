"""Lines of meaning against the budget.

Meaning is a line with content that is not a comment and not a test, measured from the
syntax tree so that a comment is a comment and a test is a test in every language. A
test file is one the policy's patterns name; a test inside a source file is found from
the tree, wherever it sits. Both are shown and neither consumes the budget.
Optimizations are counted in their own column, because the system must run with them
off. Generated code and data are shown and consume nothing. A Python docstring is meaning
and is also told apart, since the comment ratio counts it. Prose has no syntax tree and
no formatter, so a line of it is 88 characters of a paragraph, and the count does not
depend on where the author pressed return. A patch is the lines it adds and its message:
the lines it removes and the context around them are the patched code's, and the message
is prose its author wrote.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from . import lang
from .blobs import Blob, Kind, matches
from .result import Finding, Result, judged

PURPOSE = (
    "a system over the budget cannot be held whole, and a system nobody holds whole "
    "accretes duplicates"
)


COLUMNS = 88
CAPPED = frozenset({Kind.CODE, Kind.DOC, Kind.OPTIMIZATION})
UNIT = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|\||#{1,6}\s)")
FENCE = re.compile(r"^\s*(?:```|~~~)")
HTML_COMMENT = re.compile(r"^\s*<!--.*-->\s*$")
PATCH = (".patch", ".diff")
C_COMMENT = ("/*", "* ", "*/", "//")


@dataclass(frozen=True)
class Count:
    meaning: int
    comments: int
    tests: int
    language: str
    docstrings: int = 0


def mask(ranges, size: int) -> bytearray:
    out = bytearray(size)
    for start, end in ranges:
        start, end = min(start, size), min(end, size)
        out[start:end] = b"\x01" * (end - start)
    return out


def prose(text: str) -> int:
    """Lines of meaning for prose: a paragraph is its characters over 88, rounded up; a
    list item, a table row or a heading is a unit of its own; inside a fence every
    non-blank line is one and the fence lines are none. A line that is only an HTML
    comment is a pragma, not prose, and counts nothing."""
    units: list[str] = []
    fenced_lines = 0
    fenced = open_unit = False
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if HTML_COMMENT.match(raw):
            continue
        if FENCE.match(raw):
            fenced, open_unit = not fenced, False
        elif fenced:
            fenced_lines += bool(line)
        elif not line:
            open_unit = False
        elif open_unit and not UNIT.match(raw):
            units[-1] = f"{units[-1]} {line}"
        else:
            units.append(line)
            open_unit = True
    return fenced_lines + sum(-(-len(unit) // COLUMNS) for unit in units)


def patch(data: bytes) -> Count:
    """Lines of meaning for a unified diff: its message is prose, and of the diff each
    line it adds, a C-style comment line among them a comment. The message ends where
    `git am` ends it, at a lone `---` or at the diff. A `---` line followed by a `+++`
    line names a file, and is not a line removed and a line added."""
    lines = data.decode("utf-8", "replace").splitlines()
    headers = {
        n
        for n, (line, after) in enumerate(pairwise(lines))
        if line.startswith("--- ") and after.startswith("+++ ")
    }
    start = next(
        (
            n
            for n, line in enumerate(lines)
            if line == "---" or line.startswith("diff ") or n in headers
        ),
        len(lines),
    )
    meaning, comments = prose("\n".join(lines[:start])), 0
    for n, raw in enumerate(lines[start:], start):
        line = raw[1:].strip()
        if n - 1 in headers or not raw.startswith("+") or not line:
            continue
        if line == "*" or line.startswith(C_COMMENT):
            comments += 1
        else:
            meaning += 1
    return Count(meaning, comments, 0, "patch")


def measure(blob: Blob) -> Count:
    if blob.path.endswith(PATCH):
        return patch(blob.data)
    if blob.kind is Kind.DOC and blob.tree is None:
        return Count(prose(blob.data.decode("utf-8", "replace")), 0, 0, "documentation")
    size = len(blob.data)
    if blob.tree is None:
        comment = tests = contract = bytearray(size)
    else:
        root = blob.tree.root_node
        nodes = list(lang.outermost(root, lang.is_comment))
        comment = mask(((n.start_byte, n.end_byte) for n in nodes), size)
        tests = mask(lang.inline_tests(blob.tree, blob.language), size)
        opening = lang.outermost(root, lambda n: lang.is_docstring(n, blob.language))
        contract = mask(((n.start_byte, n.end_byte) for n in opening), size)

    meaning = comments = inline = docstrings = 0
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
            docstrings += all(contract[position] for position in visible)
        offset += len(line) + 1

    return Count(meaning, comments, inline, blob.language or "other", docstrings)


def run(policy, blobs: list[Blob]) -> Result:
    per_language: Counter[str] = Counter()
    optimization = 0
    by_path = 0
    inline = 0
    generated = data = 0
    docs = 0
    counted = 0
    over: list[Finding] = []

    for blob in blobs:
        count = measure(blob)
        cap = next((n for pattern, n in policy.caps if matches(blob.path, [pattern])), None)
        if blob.kind in CAPPED and cap is not None and count.meaning > cap:
            what = f"{count.meaning} lines of meaning, cap {cap}"
            over.append(Finding(where=blob.path, what=what, kind="cap"))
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

    headroom = policy.lines - counted

    table = [(name, str(count)) for name, count in per_language.most_common()]
    table.append(("--- meaning", f"{counted} / {policy.lines}"))
    if optimization or policy.optimization:
        table.append(("--- optimization", f"{optimization} / {policy.optimization_lines}"))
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
    implicit = [b.path for b in blobs if b.kind is Kind.DATA and not matches(b.path, policy.data)]
    if implicit:
        more = f", +{len(implicit) - 4} more" if len(implicit) > 4 else ""
        shown = f"{len(implicit)} file(s): {', '.join(implicit[:4])}{more}"
        table.append(("--- data by size or bytes (uncounted)", shown))

    findings = over
    limits = (
        ("budget", counted, policy.lines),
        ("optimization", optimization, policy.optimization_lines),
    )
    for where, used, limit in limits:
        if used > limit:
            what = f"{used - limit} lines of meaning over the limit"
            findings.append(Finding(where=where, what=what, kind="over"))
    return judged(
        "budget",
        PURPOSE,
        findings,
        f"{counted} lines of meaning, budget {policy.lines}",
        f"{counted} lines of meaning, {headroom} left",
        "name the concept several places are circling and write it once, delete a "
        "feature, or remove a layer. Raise the number only in a commit that says "
        "what was tried",
        table=table,
    )
