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
import re
import tomllib

from .blobs import git, git_search
from .config import MANIFESTS
from .guide import name_status
from .result import Finding, Result, passing

PURPOSE = (
    "a README that describes the system before its last concept, script or decision "
    "arrived is read by someone deciding whether to use it, and it lies to them"
)
README = "README.md"
DESIGN = "docs/DESIGN.md"
DECISIONS = "docs/decisions/"
CONCEPTS = re.compile(r"^## 2\b.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL)


def scripts(path: str, text: str) -> set[str]:
    """The console scripts a manifest declares, so a change to the set is visible."""
    name = path.rsplit("/", 1)[-1]
    if name == "pyproject.toml":
        return set(tomllib.loads(text).get("project", {}).get("scripts", {}))
    if name == "package.json":
        declared = json.loads(text).get("bin", {})
        return set(declared) if isinstance(declared, dict) else {json.loads(text).get("name", "")}
    return {entry.get("name", "") for entry in tomllib.loads(text).get("bin", [])}


def concepts(text: str) -> set[str]:
    """The words in the first column of the design's concept table."""
    section = CONCEPTS.search(text)
    if section is None:
        return set()
    rows = [line for line in section.group(0).splitlines() if line.startswith("|")]
    cells = (row.strip("|").split("|")[0].strip(" `*") for row in rows[2:])
    return {cell for cell in cells if cell}


def run(cfg, staged: bool) -> Result:
    if not staged or cfg.stealth is not None:
        return passing("description", PURPOSE, "judged on the index, in the tree")
    entries = name_status(git(cfg.root, "diff", "--cached", "--name-status", "-z"))
    touched = {path for _status, path in entries}

    def versions(path: str) -> tuple[str, str]:
        head = git_search(cfg.root, "show", f"HEAD:{path}") or ""
        index = git_search(cfg.root, "show", f":{path}") or ""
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

    findings: list[Finding] = []
    if landed and README not in touched:
        findings.append(Finding(README, "not touched while " + "; ".join(landed), kind="stale"))

    return Result(
        name="description",
        purpose=PURPOSE,
        ok=not findings,
        headline=(
            f"{len(landed)} change(s) to what the system is, README touched"
            if landed and not findings
            else "nothing landed that the README describes"
            if not landed
            else "the README was not opened"
        ),
        findings=findings,
        advice="read the README's first section against the change, and say in it what is true",
    )
