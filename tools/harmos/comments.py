"""Comment audit: how many, and which ones say nothing the code does not.

A comment that repeats its code is a second copy that will drift. A comment that
narrates history duplicates the commit log, which is accurate and the comment is not.
Both are the duplication rule applied to prose. Tests are audited too: a comment in
a test drifts like one anywhere else. So is a Python docstring, which the budget counts
as meaning and the ratio counts as a comment, since it is prose beside code either way.
A docstring whose later paragraphs restate a decision record is the reasoning written
twice; the clone check cannot hash a paraphrase, so this audit measures shared content
words against a tuned fraction, taken knowingly. The design is not compared, since by
rule it shares its vocabulary with every module.
"""

from __future__ import annotations

import re

from . import lang
from .blobs import Blob, Kind
from .budget import measure
from .exposition import NARRATION
from .policy import granted
from .result import Finding, Result

PURPOSE = (
    "a comment that restates code is a duplicate that drifts; a comment that narrates "
    "history duplicates the log, which stays accurate"
)

MARKERS = re.compile(
    r"^\s*(///|//!|/\*\*|/\*|//|#+|--+|%+|;+|\*|[rRuU]?\"{3}|[rRuU]?'{3})\s*"
    r"|\s*(\*/|\"{3}|'{3})\s*$"
)

SHEBANG = re.compile(r"^#!")

INLINE_METADATA = re.compile(r"^(///|#\s*///|\s*///)|^(requires-python|dependencies)\b")

KEEP_PRAGMA = re.compile(
    r"\b(noqa|type:\s*ignore|pragma|harmos:\s*allow|eslint-|biome-ignore|ts-(ignore|expect-error)|"
    r"prettier-ignore|allow\(|expect\(|deny\(|pylint|mypy|ruff|codegen|@ts-|SPDX|"
    r"Copyright|License|coding[:=])",
    re.IGNORECASE,
)

KEEP_WHY = re.compile(
    r"\b(because|so that|otherwise|invariant|must not|cannot|requires|safety|"
    r"workaround|upstream|spec|specification|RFC\s*\d|CVE-|ERC-|EIP-|"
    r"overflow|underflow|race|deadlock|undefined behaviou?r|"
    r"https?://|#\d{2,}|[A-Z]{2,}-\d+)",
    re.IGNORECASE,
)

HISTORY = re.compile(
    rf"\b({NARRATION}|as mentioned|earlier (?:version|commit)|this was|we (?:now|used)|"
    r"(?:changed|moved|renamed|replaced|refactor(?:ed)?|updated|fixed)\s+(?:from|to|in|the)|"
    r"old (?:version|code|way|impl)|last time|leftover)\b",
    re.IGNORECASE,
)

LABEL = re.compile(
    r"^(imports?|exports?|constants?|types?|interfaces?|helpers?|utils?|main|init|"
    r"setup|teardown|constructor|getters?|setters?|variables?|fields?|props?|state|"
    r"public|private|internal|begin|end|start|done|todo|note|hack|fixme|"
    r"step\s*\d+|section\s*\w*|[-=*#~_\s]+)[:.\s]*$",
    re.IGNORECASE,
)

OBVIOUS = re.compile(
    r"^(returns?|return|gets?|sets?|creates?|makes?|builds?|initiali[sz]es?|"
    r"loops?|iterates?|checks?|calls?|adds?|removes?|deletes?|updates?|"
    r"increments?|decrements?|prints?|logs?)\b",
    re.IGNORECASE,
)

KINDS = frozenset({Kind.CODE, Kind.TEST, Kind.OPTIMIZATION})

TODO = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
TODO_REF = re.compile(r"(#\d+|[A-Z][A-Z0-9]+-\d+|https?://)")
DECORATION = re.compile(r"([-=*#~_+/\\])\1{3,}")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
LINE_MARKER = re.compile(rb"^[ \t]*(///|//!|//|#|--|;+|%+)")


def stripped_lines(text: str) -> list[str]:
    return [cleaned for line in text.splitlines() if (cleaned := MARKERS.sub("", line).strip())]


def strip_markers(text: str) -> str:
    return " ".join(stripped_lines(text))


def identifiers(text: str) -> set[str]:
    out: set[str] = set()
    for word in WORD.findall(text):
        for piece in re.split(r"(?<=[a-z0-9])(?=[A-Z])|_", word):
            if len(piece) > 2:
                out.add(piece.lower())
    return out


def code_after(node, data: bytes) -> str:
    sibling = node.next_named_sibling
    while sibling is not None and lang.is_comment(sibling):
        sibling = sibling.next_named_sibling
    if sibling is None:
        return ""
    end = min(sibling.end_byte, sibling.start_byte + 400)
    return data[sibling.start_byte : end].decode("utf-8", "replace")


def parses_as_code(body: str, language: str) -> bool:
    if len(body) < 8 or len(WORD.findall(body)) < 2:
        return False
    if not re.search(r"[(){}\[\];=]|\breturn\b|\bif\b|\bdef\b|\bfn\b|\blet\b", body):
        return False
    tree = lang.parser_for(language).parse(body.encode())
    return not any(node.type == "ERROR" or node.is_missing for node in lang.walk(tree.root_node))


def classify(text: str, following: str, language: str) -> str | None:
    text = text.strip()
    if SHEBANG.match(text):
        return None

    lines = stripped_lines(text)
    body = " ".join(lines)
    if INLINE_METADATA.match(body):
        return None
    if not body:
        return "empty" if DECORATION.search(text) or len(text) > 3 else None

    if KEEP_PRAGMA.search(body):
        return None

    if HISTORY.search(body):
        return "history"

    if TODO.search(body) and not TODO_REF.search(body):
        return "todo-without-reference"

    if KEEP_WHY.search(body):
        return None

    if DECORATION.search(lines[0]) or LABEL.match(body):
        return "label"

    if parses_as_code("\n".join(lines), language):
        return "commented-out-code"

    words = identifiers(body)
    if words and len(words) <= 8 and following and words <= identifiers(following):
        return "restates-code"

    if OBVIOUS.match(body) and len(body.split()) <= 6:
        return "obvious"

    return None


def starts_line(data: bytes, node) -> bool:
    return not data[node.start_byte - node.start_point[1] : node.start_byte].strip()


def marker(node) -> bytes | None:
    found = LINE_MARKER.match(node.text)
    return found.group(1) if found else None


def continues(data: bytes, previous, node) -> bool:
    return (
        lang.is_comment(previous)
        and lang.is_comment(node)
        and node.start_point[0] == previous.start_point[0] + 1
        and starts_line(data, previous)
        and starts_line(data, node)
        and marker(previous) is not None
        and marker(previous) == marker(node)
    )


def blocks(blob: Blob) -> list[list]:
    """The units the audit judges. A run of line comments on consecutive lines, each
    starting its line and sharing a marker, is one block, because a doc comment is one
    text written across lines; any other comment or docstring is a unit on its own."""
    units: list[list] = []
    for node in lang.outermost(
        blob.tree.root_node, lambda n: lang.is_comment(n) or lang.is_docstring(n, blob.language)
    ):
        if units and continues(blob.data, units[-1][-1], node):
            units[-1].append(node)
        else:
            units.append([node])
    return units


RESTATES_DOCS = 0.4
CONTENT = re.compile(r"[a-z]{5,}")
RECORDS = "/decisions/"


def vocabulary(text: str) -> set[str]:
    return set(CONTENT.findall(text.lower()))


def records(blobs: list[Blob]) -> list[tuple[str, set[str]]]:
    """The decision records, as the content words each holds."""
    return [
        (b.path, vocabulary(b.data.decode("utf-8", "replace")))
        for b in blobs
        if b.kind is Kind.DOC and RECORDS in f"/{b.path}"
    ]


def restates(text: str, kept: list[tuple[str, set[str]]]) -> str | None:
    """The record a comment's paragraphs after the first mostly restate, by content
    words shared above RESTATES_DOCS, or None. The first paragraph is the contract and
    is never judged here."""
    later = re.split(r"\n\s*\n", text.strip(), maxsplit=1)
    if len(later) < 2:
        return None
    words = vocabulary(later[1])
    if len(words) < 12:
        return None
    for path, held in kept:
        if len(words & held) / len(words) >= RESTATES_DOCS:
            return path
    return None


def audit(
    blob: Blob, allowed: list[tuple[int, int]], kept: list[tuple[str, set[str]]]
) -> tuple[int, list[Finding]]:
    if blob.tree is None or blob.language is None:
        return 0, []

    findings: list[Finding] = []
    units = blocks(blob)
    for unit in units:
        line = unit[0].start_point[0] + 1
        if any(first <= line <= last for first, last in allowed):
            continue
        text = "\n".join(
            blob.data[n.start_byte : n.end_byte].decode("utf-8", "replace") for n in unit
        )
        kind = classify(text, code_after(unit[-1], blob.data), blob.language)
        record = restates(text, kept) if kind is None else None
        if kind is None and record is None:
            continue
        snippet = f"restates {record}" if record else strip_markers(text)[:90] or text.strip()[:90]
        kind = kind or "restates-docs"
        findings.append(Finding(where=f"{blob.path}:{line}", what=snippet, kind=kind))
    return len(units), findings


def run(policy, blobs: list[Blob], scope: set[str] | None = None) -> Result:
    comment_lines = 0
    meaning_lines = 0
    audited = [b for b in blobs if b.kind in KINDS and (scope is None or b.path in scope)]
    ranges, findings = granted(policy, audited, "comments")
    kept = records(blobs)

    for blob in blobs:
        if blob.kind not in KINDS:
            continue
        count = measure(blob)
        meaning_lines += count.meaning + count.tests
        comment_lines += count.comments + count.docstrings
        if scope is not None and blob.path not in scope:
            continue
        _total, found = audit(blob, ranges.get(blob.path, []), kept)
        findings.extend(found)

    ratio = comment_lines / meaning_lines if meaning_lines else 0.0
    too_many = ratio > policy.max_comment_ratio
    too_spurious = len(findings) > policy.max_spurious
    ok = not (too_many or too_spurious)

    table = [
        ("comment lines", str(comment_lines)),
        ("lines of meaning", str(meaning_lines)),
        ("ratio", f"{ratio:.3f} / {policy.max_comment_ratio:.3f}"),
        ("spurious", f"{len(findings)} / {policy.max_spurious}"),
    ]

    headline = (
        f"{len(findings)} spurious, ratio {ratio:.3f}"
        if not ok
        else f"ratio {ratio:.3f}, nothing spurious"
    )

    return Result(
        name="comments",
        purpose=PURPOSE,
        ok=ok,
        headline=headline,
        findings=findings,
        table=table,
        advice=(
            "delete each one, or replace it with the reason the code cannot state: an "
            "invariant, a workaround and what breaks without it, or a reference"
        ),
    )
