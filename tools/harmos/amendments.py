"""Changes to the governed tiers, listed so the ratifier sees them.

rules/05-constitution.md says who may change the rules, the hook and the thresholds,
and that each change needs a commit that says why. The gate cannot read the message it
is about to guard, so this check never fails. It names every governed path in the
change and every value in harmos.toml that moved, so an amendment is never silent.
"""

from __future__ import annotations

import tomllib

from .config import FILENAME
from .report import Finding, Result
from .source import git, git_search, matches

PURPOSE = (
    "a rule changed as a side effect of other work is a rule nobody ratified, and the "
    "person committing is the only one who can"
)


def flatten(table: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, f"{name}."))
        else:
            out[name] = value
    return out


def changed_values(before: str, after: str) -> list[tuple[str, object, object]]:
    old = flatten(tomllib.loads(before))
    new = flatten(tomllib.loads(after))
    keys = sorted(set(old) | set(new))
    return [(key, old.get(key), new.get(key)) for key in keys if old.get(key) != new.get(key)]


def changed_paths(root, staged: bool) -> list[str]:
    listing = git(root, "diff", "--cached", "--name-only", "-z")
    if not staged:
        listing += git(root, "diff", "--name-only", "-z")
    return sorted(set(filter(None, listing.split("\0"))))


def policy_text(root, staged: bool) -> str:
    if staged:
        return git_search(root, "show", f":{FILENAME}") or ""
    path = root / FILENAME
    return path.read_text() if path.is_file() else ""


def run(cfg, staged: bool) -> Result:
    touched = [p for p in changed_paths(cfg.root, staged) if matches(p, cfg.amendments)]
    findings = [Finding(where=path, what="governed path changed", kind="tier") for path in touched]
    if FILENAME in touched:
        before = git_search(cfg.root, "show", f"HEAD:{FILENAME}") or ""
        for key, old, new in changed_values(before, policy_text(cfg.root, staged)):
            findings.append(
                Finding(where=f"{FILENAME}:{key}", what=f"{old} -> {new}", kind="value")
            )

    return Result(
        name="amendments",
        purpose=PURPOSE,
        ok=True,
        headline=(
            f"AMENDMENT: {len(touched)} governed file(s) changed"
            if touched
            else "no governed file changed"
        ),
        findings=findings,
        table=[("governed", ", ".join(cfg.amendments))],
    )
