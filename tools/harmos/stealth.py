"""Stealth: nothing in the tree names the tool.

When the policy lives under the git directory, the tree is someone else's, and the
one thing stealth promises is that it stays clean: no policy, no hook, no guide, and
no comment or message that names the tool. This step keeps that promise where it can
be kept mechanically, by failing on any tracked file that contains the word.
"""

from __future__ import annotations

import os
import re

from .blobs import Blob
from .result import Finding, Result

PURPOSE = (
    "a tree that must not carry the tool must not name it either, or the stealth was a "
    "wish rather than a property"
)

TRACE = re.compile(rb"harmos", re.IGNORECASE)


def run(policy, blobs: list[Blob]) -> Result:
    hidden = os.path.relpath(policy.stealth, policy.root) + "/"
    findings = [
        Finding(f"{blob.path}:{number}", "names the tool", kind="trace")
        for blob in blobs
        if not blob.path.startswith(hidden)
        for number, line in enumerate(blob.data.split(b"\n"), start=1)
        if TRACE.search(line)
    ]
    return Result(
        name="stealth",
        purpose=PURPOSE,
        ok=not findings,
        headline=(
            "no trace of the tool in the tree"
            if not findings
            else f"{len(findings)} trace(s) of the tool in the tree"
        ),
        findings=findings,
        table=[("artifacts", str(policy.stealth))],
        advice=(
            "remove the word from the tree; in stealth the policy, the hook, the guide and "
            "the allowances all live under the git directory"
        ),
    )
