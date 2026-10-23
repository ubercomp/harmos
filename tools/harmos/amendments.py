"""Changes to the governed tiers, listed so the ratifier sees them.

rules/05-constitution.md says who may change the rules, the hook and the thresholds,
and that each change needs a commit that says why. The gate cannot read the message it
is about to guard, so this check never fails. It names every governed path in the
change, every value in harmos.toml that moved, and every allowance added, so an
amendment is never silent.

The policy file and the hook directory are governed by the constitution, not by the
policy, so they come from the file name and from git rather than from a setting that
could remove them. The policy only adds paths.
"""

from __future__ import annotations

import tomllib
from collections import Counter

from . import lang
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


def hook_dir(root) -> str | None:
    """The tracked hook directory, if core.hooksPath names one inside the repository."""
    found = git_search(root, "config", "core.hooksPath")
    if found is None:
        return None
    path = found.strip().rstrip("/")
    return None if path.startswith(("/", ".git/")) else path


def governed(cfg) -> list[str]:
    patterns = [f"/{FILENAME}"]
    hooks = hook_dir(cfg.root)
    if hooks:
        patterns.append(f"/{hooks}/*")
    return [*patterns, *cfg.amendments]


def changed_paths(root, staged: bool) -> list[str]:
    listing = git(root, "diff", "--cached", "--name-only", "-z")
    if not staged:
        listing += git(root, "diff", "--name-only", "-z")
        listing += git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(set(filter(None, listing.split("\0"))))


def policy_text(root, staged: bool) -> str:
    if staged:
        return git_search(root, "show", f":{FILENAME}") or ""
    path = root / FILENAME
    return path.read_text() if path.is_file() else ""


def grants(path: str, text: str) -> list[lang.Allowance]:
    data = text.encode()
    tree, _language = lang.parse(path, data)
    return lang.allowances(tree, data)


def added_allowances(root, staged: bool) -> list[tuple[str, int, str, str]]:
    """Allowances in the changed files that HEAD does not have, as (path, line, check,
    reason), read through the same parser the checks use."""
    out = []
    for path in changed_paths(root, staged):
        if staged:
            after = git_search(root, "show", f":{path}")
        else:
            after = (root / path).read_text() if (root / path).is_file() else None
        if after is None:
            continue
        head = git_search(root, "show", f"HEAD:{path}") or ""
        before = Counter((g.check, g.reason) for g in grants(path, head))
        for grant in grants(path, after):
            key = (grant.check, grant.reason)
            if before[key] > 0:
                before[key] -= 1
                continue
            out.append((path, grant.first_line, grant.check, grant.reason))
    return out


def run(cfg, staged: bool) -> Result:
    patterns = governed(cfg)
    touched = [p for p in changed_paths(cfg.root, staged) if matches(p, patterns)]
    findings = [Finding(where=path, what="governed path changed", kind="tier") for path in touched]
    if FILENAME in touched:
        before = git_search(cfg.root, "show", f"HEAD:{FILENAME}") or ""
        for key, old, new in changed_values(before, policy_text(cfg.root, staged)):
            findings.append(
                Finding(where=f"{FILENAME}:{key}", what=f"{old} -> {new}", kind="value")
            )

    grants = added_allowances(cfg.root, staged)
    findings += [
        Finding(f"{path}:{line}", f"allow {check}: {reason or 'NO REASON'}", kind="allowance")
        for path, line, check, reason in grants
    ]
    parts = []
    if touched:
        parts.append(f"{len(touched)} governed file(s) changed")
    if grants:
        parts.append(f"{len(grants)} allowance(s) added")

    table = [("governed", ", ".join(patterns))]
    if cfg.stealth is not None:
        table.append(("policy", f"{cfg.stealth / FILENAME}, outside the tree and unlisted"))

    return Result(
        name="amendments",
        purpose=PURPOSE,
        ok=True,
        headline=f"AMENDMENT: {', '.join(parts)}" if parts else "no governed file changed",
        findings=findings,
        table=table,
    )
