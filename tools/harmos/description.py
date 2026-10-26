"""The description, and the changes that oblige it to move.

The guide's co-change check notices a file added without the guide being touched. The
same forgetting reaches the description: a console script, a concept or a decision
record lands, and the README still describes the system before it. When one of those
lands, the same commit touches the README. Crude in the way the guide check is crude,
since it cannot tell whether the words are right, only that they were opened; whether
the design's statement of scope still holds is a question the propose-commit skill
asks, because no check can answer it.
"""

from __future__ import annotations

import json
import os
import re
import tomllib

from .blobs import Blob, git, git_search, name_status
from .policy import MANIFESTS
from .result import Finding, Result, judged

PURPOSE = (
    "a README that describes the system before its last concept, script or decision "
    "arrived is read by someone deciding whether to use it, and it lies to them"
)
README = "README.md"
DESIGN = "docs/DESIGN.md"
DECISIONS = "docs/decisions/"
CONCEPTS = re.compile(r"^## 2\b.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL)
FIELDS = re.compile(r"^### (.+?)\n(.*?)(?=^### |\Z)", re.MULTILINE | re.DOTALL)
COLUMN = "essential or derived"


def scripts(path: str, text: str) -> set[str]:
    """The console scripts a manifest declares, so a change to the set is visible; a
    manifest absent from one side of the change declares none there."""
    if not text:
        return set()
    name = path.rsplit("/", 1)[-1]
    if name == "pyproject.toml":
        return set(tomllib.loads(text).get("project", {}).get("scripts", {}))
    if name == "package.json":
        declared = json.loads(text).get("bin", {})
        return set(declared) if isinstance(declared, dict) else {json.loads(text).get("name", "")}
    return {entry.get("name", "") for entry in tomllib.loads(text).get("bin", [])}


def concepts(text: str) -> set[str]:
    """The words in the first column of the design's concept table, which ends where the
    first field table begins."""
    section = CONCEPTS.search(text)
    if section is None:
        return set()
    table = section.group(0).split("\n### ")[0]
    rows = [line for line in table.splitlines() if line.startswith("|")]
    cells = (row.strip("|").split("|")[0].strip(" `*") for row in rows[2:])
    return {cell for cell in cells if cell}


def fields(text: str) -> list[Finding]:
    """A concept that is a value lists its fields under its own heading in the design's
    second section, each marked essential or derived. The check sees that the column is
    there and that every cell starts with one of the two words; whether a marking is
    right is the review's."""
    section = CONCEPTS.search(text)
    if section is None:
        return []
    known = concepts(text)
    findings: list[Finding] = []
    for name, body in FIELDS.findall(section.group(0)):
        where = f"{DESIGN}: ### {name}"
        rows = [line.strip("|").split("|") for line in body.splitlines() if line.startswith("|")]
        if name.strip(" `*") not in known:
            what = "has a field table and no row in the concept table"
            findings.append(Finding(where, what, kind="fields"))
        if len(rows) < 2 or len(rows[0]) < 2 or rows[0][1].strip().lower() != COLUMN:
            what = f"its field table has no column headed {COLUMN}"
            findings.append(Finding(where, what, kind="fields"))
            continue
        for row in rows[2:]:
            cell = row[1].strip().lower() if len(row) > 1 else ""
            if not cell.startswith(("essential", "derived")):
                what = f"field {row[0].strip(' `')} is neither essential nor derived"
                findings.append(Finding(where, what, kind="fields"))
    return findings


def run(policy, blobs: list[Blob], staged: bool) -> Result:
    design_path = DESIGN
    if policy.stealth is not None:
        design_path = os.path.relpath(policy.stealth / "DESIGN.md", policy.root)
    design = next((b for b in blobs if b.path == design_path), None)
    findings = fields(design.data.decode("utf-8", "replace")) if design is not None else []
    advice = (
        "read the README against the change and say what is true; mark each field "
        "essential or derived, and delete a derived one for a function"
    )
    if not staged or policy.stealth is not None:
        clean = "the description holds; the README's co-change is judged on the index"
        return judged(
            "description", PURPOSE, findings, f"{len(findings)} finding(s)", clean, advice
        )

    entries = name_status(git(policy.root, "diff", "--cached", "--name-status", "-z"))
    touched = {path for _status, path in entries}

    def versions(path: str) -> tuple[str, str]:
        head = git_search(policy.root, "show", f"HEAD:{path}") or ""
        index = git_search(policy.root, "show", f":{path}") or ""
        return head, index

    landed: list[str] = []
    for status, path in entries:
        if path.startswith(DECISIONS) and status[0] in "AD":
            landed.append(f"{path} {'added' if status[0] == 'A' else 'removed'}")
        if path.rsplit("/", 1)[-1] in MANIFESTS:
            head, index = versions(path)
            moved = scripts(path, head) ^ scripts(path, index)
            if moved:
                landed.append(f"console script(s) {', '.join(sorted(moved))} in {path}")
    if DESIGN in touched:
        head, index = versions(DESIGN)
        moved = concepts(head) ^ concepts(index)
        if moved:
            landed.append(f"concept(s) {', '.join(sorted(moved))} in {DESIGN}")
    if landed and README not in touched:
        findings.append(Finding(README, "not touched while " + "; ".join(landed), kind="stale"))

    clean = (
        f"{len(landed)} change(s) to what the system is, README touched"
        if landed
        else "nothing landed that the README describes"
    )
    return judged("description", PURPOSE, findings, f"{len(findings)} finding(s)", clean, advice)
