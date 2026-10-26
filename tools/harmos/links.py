"""Cross-references are derived too: a path written in prose claims a file exists, a
section reference claims a heading exists, and a cited entry claims the sources file
has it.

Renaming a file without updating every reference is the same drift the generator
prevents, in miniature. The patterns that must resolve are declared in harmos.toml, so
a path the reader is told to create is not mistaken for a reference to one that
should already be there. A path exists when the tree has it, whether or not the policy
audits it, so an excluded file is not a dangling reference and the line that excludes
it is not a lie.
"""

from __future__ import annotations

import re
import tomllib
from fnmatch import fnmatch

from .blobs import Blob, Kind
from .policy import SOURCES
from .result import Finding, Result, judged, passing

PURPOSE = (
    "a path written in prose is a claim that the file exists, and a rename that "
    "misses one leaves a reference pointing nowhere"
)

CANDIDATE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]*\.[A-Za-z0-9]+|[A-Za-z0-9_][A-Za-z0-9._/-]*/")
SECTION = re.compile(r"`([^`\s]+)` §(\d+)")
ENTRIES = re.compile(r"entr(?:y|ies) ((?:`[a-z0-9-]+`(?:,? (?:and )?)?)+)")
ENTRY = re.compile(r"`([a-z0-9-]+)`")
HEADING = re.compile(r"^#{1,6}\s+(\d+)\.", re.MULTILINE)

SCANNED = ("*.md", "*.toml", "*.py", "*.ts", "*.js", "*.json", "*.sh", "*.yaml", "*.yml")

KINDS = frozenset({Kind.CODE, Kind.DOC, Kind.OPTIMIZATION})


def wanted(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


def source_ids(blobs: list[Blob]) -> set[str]:
    sources = next((b for b in blobs if b.path == SOURCES), None)
    if sources is None:
        return set()
    return {entry["id"] for entry in tomllib.loads(sources.data.decode()).get("source", [])}


def run(policy, blobs: list[Blob], tree: list[str] = ()) -> Result:
    if not policy.must_resolve:
        return passing("links", PURPOSE, "no reference patterns declared")

    present = {blob.path for blob in blobs} | set(tree)
    text_of = {b.path: b.data.decode("utf-8", "replace") for b in blobs if b.kind in KINDS}
    sections = {path: set(HEADING.findall(text)) for path, text in text_of.items()}
    ids = source_ids(blobs)
    directories = {
        "/".join(parts[:depth])
        for parts in (path.split("/") for path in present)
        for depth in range(1, len(parts))
    }
    findings: list[Finding] = []
    checked = 0

    for blob in blobs:
        if blob.kind not in KINDS or not wanted(blob.path, list(SCANNED)):
            continue
        text = text_of[blob.path]
        for number, line in enumerate(text.splitlines(), start=1):
            for file, section in SECTION.findall(line):
                checked += 1
                if file not in present:
                    what = f"{file} does not exist"
                elif section not in sections.get(file, set()):
                    what = f"{file} has no section {section}"
                else:
                    continue
                findings.append(Finding(where=f"{blob.path}:{number}", what=what, kind="dangling"))
            for run in ENTRIES.findall(line):
                for entry in ENTRY.findall(run):
                    checked += 1
                    if entry not in ids:
                        what = f"{entry} is not in {SOURCES}"
                        findings.append(Finding(f"{blob.path}:{number}", what, kind="dangling"))
            for found in CANDIDATE.findall(line):
                reference = found.rstrip("/")
                if not wanted(reference, policy.must_resolve):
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

    return judged(
        "links",
        PURPOSE,
        findings,
        f"{len(findings)} reference(s) point nowhere",
        f"{checked} reference(s) resolve",
        "fix the reference, or rename the file back, or add the missing file",
        table=[("patterns", ", ".join(policy.must_resolve))],
    )
