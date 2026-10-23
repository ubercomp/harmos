"""Comment audit: how many, and which ones say nothing the code does not.

A comment that repeats its code is a second copy that will drift. A comment that
narrates history duplicates the commit log, which is accurate and the comment is not.
Both are the duplication rule applied to prose. Tests are audited too: a comment in
a test drifts like one anywhere else. So is a Python docstring, which is the one
comment the budget counts as meaning.
"""

from __future__ import annotations

import re

from . import lang
from .budget import measure
from .config import allowances
from .report import Finding, Result
from .source import Blob, Kind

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
    r"\b(previously|used to|formerly|as discussed|as mentioned|earlier|"
    r"this was|we (?:now|used|changed|moved|renamed|replaced|removed|added)|"
    r"(?:changed|moved|renamed|replaced|refactor(?:ed)?|updated|fixed)\s+(?:from|to|in|the)|"
    r"no longer|old (?:version|code|way|impl)|new (?:version|impl)\b|"
    r"last (?:session|time|iteration)|per (?:our|the) (?:discussion|conversation)|"
    r"for now|temporary(?:ly)?|leftover|legacy code)\b",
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
DECORATION = re.compile(r"(.)\1{3,}")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")


def strip_markers(text: str) -> str:
    lines = []
    for line in text.splitlines():
        cleaned = MARKERS.sub("", line).strip()
        if cleaned:
            lines.append(cleaned)
    return " ".join(lines).strip()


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
    if SHEBANG.match(text.strip()):
        return None

    body = strip_markers(text)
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

    if DECORATION.search(body) or LABEL.match(body):
        return "label"

    if parses_as_code(body, language):
        return "commented-out-code"

    words = identifiers(body)
    if words and len(words) <= 8 and following and words <= identifiers(following):
        return "restates-code"

    if OBVIOUS.match(body) and len(body.split()) <= 6:
        return "obvious"

    return None


def audit(blob: Blob, allowed: list[tuple[int, int]]) -> tuple[int, list[Finding]]:
    if blob.tree is None or blob.language is None:
        return 0, []

    total = 0
    findings: list[Finding] = []
    for node in lang.walk(blob.tree.root_node):
        if not (lang.is_comment(node) or lang.is_docstring(node, blob.language)):
            continue
        total += 1
        line = node.start_point[0] + 1
        if any(first <= line <= last for first, last in allowed):
            continue
        text = blob.data[node.start_byte : node.end_byte].decode("utf-8", "replace")
        kind = classify(text, code_after(node, blob.data), blob.language)
        if kind is None:
            continue
        snippet = strip_markers(text)[:90] or text.strip()[:90]
        findings.append(
            Finding(
                where=f"{blob.path}:{node.start_point[0] + 1}",
                what=snippet,
                kind=kind,
            )
        )
    return total, findings


def run(cfg, blobs: list[Blob], scope: set[str] | None = None) -> Result:
    comment_lines = 0
    meaning_lines = 0
    findings: list[Finding] = []
    policy: dict[str, list[tuple[int, int]]] = {}
    for path, first, last, reason in allowances(cfg, "comments"):
        if reason:
            policy.setdefault(path, []).append((first, last))
        else:
            findings.append(
                Finding(f"{path}:{first}", "allow comments without a reason", kind="allowance")
            )

    for blob in blobs:
        if blob.kind not in KINDS:
            continue
        count = measure(blob)
        meaning_lines += count.meaning + count.tests
        comment_lines += count.comments
        if scope is not None and blob.path not in scope:
            continue
        allowed = list(policy.get(blob.path, []))
        for grant in lang.allowances(blob.tree, blob.data):
            if grant.check != "comments":
                continue
            if grant.reason:
                allowed.append((grant.first_line, grant.last_line))
            else:
                where = f"{blob.path}:{grant.first_line}"
                findings.append(Finding(where, "allow comments without a reason", kind="allowance"))
        _total, found = audit(blob, allowed)
        findings.extend(found)

    ratio = comment_lines / meaning_lines if meaning_lines else 0.0
    too_many = ratio > cfg.max_comment_ratio
    too_spurious = len(findings) > cfg.max_spurious
    ok = not (too_many or too_spurious)

    table = [
        ("comment lines", str(comment_lines)),
        ("lines of meaning", str(meaning_lines)),
        ("ratio", f"{ratio:.3f} / {cfg.max_comment_ratio:.3f}"),
        ("spurious", f"{len(findings)} / {cfg.max_spurious}"),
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
