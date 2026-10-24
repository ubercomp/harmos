"""Narration in documentation: the phrases a reader who was not there cannot follow.

rules/15-exposition.md forbids writing from the moment of discovery, and most of its
words are also ordinary English: "now", "new", "updated" are left to review. The phrases
here have no other reading. The comment audit shares them, since a comment that narrates
is the same failure in code. A document that quotes the words carries
`harmos: allow exposition because <reason>` in an HTML comment, on the user's say-so.
"""

from __future__ import annotations

import re

from .config import granted
from .report import Finding, Result
from .source import Blob, Kind

PURPOSE = (
    "an artifact that narrates its own discovery is read by someone who was not there, "
    "and every such phrase sends them to a moment they cannot see"
)

NARRATION = (
    r"as (?:we )?discussed|previously|formerly|"
    r"we (?:tried|changed|moved|renamed|replaced|removed|added|decided)|I decided|"
    r"(?:last|previous|earlier|prior) (?:session|attempt|conversation|iteration)|"
    r"per (?:our|the) (?:discussion|conversation)|legacy|temporar(?:y|ily)|for now|"
    r"this was originally|it turned out|used to (?:be|have|do)"
)
PATTERN = re.compile(rf"\b(?:{NARRATION})\b", re.IGNORECASE)
URL = re.compile(r"https?://\S+")


def run(cfg, blobs: list[Blob]) -> Result:
    prose = [b for b in blobs if b.kind is Kind.DOC]
    ranges, findings = granted(cfg, prose, "exposition")
    for blob in prose:
        allowed = ranges.get(blob.path, [])
        text = blob.data.decode("utf-8", "replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if any(first <= number <= last for first, last in allowed):
                continue
            for found in PATTERN.finditer(URL.sub("", line)):
                what = f"narrates: {found.group(0)!r}"
                findings.append(Finding(f"{blob.path}:{number}", what, kind="narration"))

    return Result(
        name="exposition",
        purpose=PURPOSE,
        ok=not findings,
        headline=f"{len(findings)} narration(s)"
        if findings
        else "no narration in the documentation",
        findings=findings,
        advice=(
            "write the present tense of a thing that simply is; the journey goes in the "
            "commit message or a dated decision record"
        ),
    )
