"""Cross-references are derived too: a path written in prose claims a file exists.

Renaming a file without updating every reference is the same drift the generator
prevents, in miniature. The patterns that must resolve are declared in harmos.toml, so
a path the reader is told to create is not mistaken for a reference to one that
should already be there.
"""

from __future__ import annotations

import re
from fnmatch import fnmatch

from .report import Finding, Result
from .source import Blob, matches

PURPOSE = (
    "a path written in prose is a claim that the file exists, and a rename that "
    "misses one leaves a reference pointing nowhere"
)

CANDIDATE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]*\.[A-Za-z0-9]+|[A-Za-z0-9_][A-Za-z0-9._/-]*/")

SCANNED = ("*.md", "*.toml", "*.py", "*.ts", "*.js", "*.json", "*.sh", "*.yaml", "*.yml")


def wanted(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


def run(cfg, blobs: list[Blob]) -> Result:
    if not cfg.must_resolve:
        return Result(
            name="links",
            purpose=PURPOSE,
            ok=True,
            headline="no reference patterns declared",
        )

    present = {blob.path for blob in blobs}
    directories = {
        "/".join(parts[:depth])
        for parts in (blob.path.split("/") for blob in blobs)
        for depth in range(1, len(parts))
    }
    findings: list[Finding] = []
    checked = 0

    for blob in blobs:
        if not wanted(blob.path, list(SCANNED)):
            continue
        if matches(blob.path, cfg.generated) or matches(blob.path, cfg.tests):
            continue
        text = blob.data.decode("utf-8", "replace")
        for number, line in enumerate(text.splitlines(), start=1):
            for found in CANDIDATE.findall(line):
                reference = found.rstrip("/")
                if not wanted(reference, cfg.must_resolve):
                    continue
                checked += 1
                if reference in present or reference in directories:
                    continue
                findings.append(
                    Finding(
                        where=f"{blob.path}:{number}",
                        what=f"{reference} does not exist",
                        kind="dangling",
                    )
                )

    return Result(
        name="links",
        purpose=PURPOSE,
        ok=not findings,
        headline=(
            f"{checked} reference(s) resolve"
            if not findings
            else f"{len(findings)} reference(s) point nowhere"
        ),
        findings=findings,
        table=[("patterns", ", ".join(cfg.must_resolve))],
        advice="fix the reference, or rename the file back, or add the missing file",
    )
