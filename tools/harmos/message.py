"""The commit message, checked where git hands it over.

rules/10-commit.md forbids any trailer or phrase that credits a model or tool, a
session link and a marker emoji, and wants one subject line under 72 characters. A
dependency named as a dependency is not a credit and passes. The pre-commit gate
cannot see the message, so this check runs from the commit-msg hook on the file git
passes it, and in stealth it also refuses the name of the tool. A message that must name
a forbidden phrase, because it changes the list or the rule, carries
`harmos: allow message because <reason>` on the user's say-so; the allowance covers the
phrase patterns and nothing else. A project whose own policy requires disclosing the
tools behind a change names the trailers it requires under `message.disclosure`, and a
line that is one of those trailers may name the tool; every other line is held to the
patterns.
"""

from __future__ import annotations

import re

from . import lang
from .result import Finding, Result, judged

PURPOSE = (
    "a commit message is read years later by someone deciding what a change was for, "
    "and the identity of the typing mechanism tells them nothing and dates the artifact"
)
SCISSORS = "# ------------------------ >8 ------------------------"
TRACE = re.compile("harmos", re.IGNORECASE)


def recorded(text: str) -> list[str]:
    """The message as git will record it: comment lines dropped, nothing past the
    scissors, no leading blank lines."""
    kept: list[str] = []
    for line in text.splitlines():
        if line.startswith(SCISSORS):
            break
        if not line.startswith("#"):
            kept.append(line)
    while kept and not kept[0].strip():
        kept.pop(0)
    return kept


def run(policy, text: str) -> Result:
    lines = recorded(text)
    findings: list[Finding] = []
    subject = lines[0] if lines else ""
    if not subject.strip():
        findings.append(Finding("subject", "empty", kind="subject"))
    elif len(subject) > policy.max_subject:
        what = f"{len(subject)} characters, limit {policy.max_subject}"
        findings.append(Finding("subject", what, kind="subject"))
    if len(lines) > 1 and lines[1].strip():
        findings.append(
            Finding("line 2", "the body does not start with a blank line", kind="subject")
        )

    allowed = False
    for number, line in enumerate(lines, start=1):
        grant = lang.ALLOWANCE.search(line)
        if grant and grant["check"] == "message":
            if grant["reason"].strip():
                allowed = True
            else:
                what = "allow message without a reason"
                findings.append(Finding(f"line {number}", what, kind="allowance"))

    disclosed = tuple(f"{name}:".lower() for name in policy.disclosure)
    for number, line in enumerate(lines, start=1):
        patterns = () if allowed or line.lower().startswith(disclosed) else policy.forbidden
        for pattern in patterns:
            for found in re.finditer(pattern, line, re.IGNORECASE):
                what = f"names a machine: {found.group(0)!r}"
                findings.append(Finding(f"line {number}", what, kind="machine"))
        if policy.stealth is not None and TRACE.search(line):
            findings.append(Finding(f"line {number}", "names the tool", kind="trace"))

    return judged(
        "message",
        PURPOSE,
        findings,
        f"{len(findings)} finding(s)",
        "the message is for the reader",
        "state what changed and why, in the imperative, under the subject limit, with a "
        "blank line before the body and no trailer, phrase or link that names a tool",
    )
