"""Changes to the governed tiers, listed so the ratifier sees them.

rules/05-constitution.md says who may change the rules, the hook and the thresholds,
and that each change needs a commit that says why. The gate cannot read the message it
is about to guard, so this check never fails. It names every governed path in the
change, every value in harmos.toml that moved, every allowance added, and every new
file that lands under a pattern keeping it out of the count, so an amendment is never
silent and neither is the cheapest way around one.

The policy file and the hook directory are governed by the constitution, not by the
policy, so they come from the file name and from git rather than from a setting that
could remove them. The policy only adds paths.
"""

from __future__ import annotations

import tomllib
from collections import Counter

from . import lang
from .blobs import git, git_search, matches, tracked
from .policy import FILENAME, TEMPLATE, governed
from .result import Finding, Result

PURPOSE = (
    "a rule changed as a side effect of other work is a rule nobody ratified, and the "
    "person committing is the only one who can"
)
UNCOUNTING = (
    "paths.exclude",
    "paths.data",
    "paths.generated",
    "paths.tests",
    "clones.exempt",
    "dead.roots",
    "guide.exempt",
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
        listing += git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(set(filter(None, listing.split("\0"))))


def policy_text(policy, staged: bool) -> str:
    if policy.stealth is not None:
        return (policy.stealth / FILENAME).read_text()
    if staged:
        return git_search(policy.root, "show", f":{FILENAME}") or ""
    path = policy.root / FILENAME
    return path.read_text() if path.is_file() else ""


def drift(policy, staged: bool) -> list[Finding]:
    """Each scalar the policy sets to a value other than the installed template's, so a
    project sees the bundle's default move under it, and each entry a list that takes
    something out of a check holds beyond the template's. Other lists are the project's
    own choices and are not compared. Information, never a failure."""
    own = flatten(tomllib.loads(policy_text(policy, staged)))
    shipped = flatten(TEMPLATE)
    out = []
    for key in sorted(own):
        if key not in shipped or own[key] == shipped[key]:
            continue
        if isinstance(own[key], list):
            extra = [entry for entry in own[key] if entry not in shipped[key]]
            if key in UNCOUNTING and extra:
                what = f"adds {', '.join(map(str, extra))} beyond the template"
                out.append(Finding(f"{FILENAME}:{key}", what, kind="drift"))
        else:
            what = f"{own[key]} here, {shipped[key]} in the template"
            out.append(Finding(f"{FILENAME}:{key}", what, kind="drift"))
    return out


def arrivals(policy, staged: bool) -> list[Finding]:
    """Files this change adds under a pattern that keeps them out of the count. A new
    test is the ordinary arrival and is not listed; moving code under a tests directory
    is left to review."""
    lists = (
        ("paths.exclude", policy.exclude),
        ("paths.data", policy.data),
        ("paths.generated", policy.generated),
    )
    known = tracked(policy.root)
    out = []
    for path in changed_paths(policy.root, staged):
        if path in known:
            continue
        for key, patterns in lists:
            if matches(path, patterns):
                what = f"lands outside the count under {key}"
                out.append(Finding(where=path, what=what, kind="uncounted"))
                break
    return out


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
            file = root / path
            after = file.read_bytes().decode("utf-8", "replace") if file.is_file() else None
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


def run(policy, staged: bool) -> Result:
    patterns = [*governed(policy), *policy.amendments]
    touched = [p for p in changed_paths(policy.root, staged) if matches(p, patterns)]
    findings = [Finding(where=path, what="governed path changed", kind="tier") for path in touched]
    if FILENAME in touched:
        before = git_search(policy.root, "show", f"HEAD:{FILENAME}") or ""
        for key, old, new in changed_values(before, policy_text(policy, staged)):
            findings.append(
                Finding(where=f"{FILENAME}:{key}", what=f"{old} -> {new}", kind="value")
            )

    grants = added_allowances(policy.root, staged)
    findings += [
        Finding(f"{path}:{line}", f"allow {check}: {reason or 'NO REASON'}", kind="allowance")
        for path, line, check, reason in grants
    ]
    arrived = arrivals(policy, staged)
    findings += arrived
    parts = []
    if touched:
        parts.append(f"{len(touched)} governed file(s) changed")
    if grants:
        parts.append(f"{len(grants)} allowance(s) added")
    if arrived:
        parts.append(f"{len(arrived)} file(s) land outside the count")

    drifted = drift(policy, staged)
    findings += drifted
    headline = f"AMENDMENT: {', '.join(parts)}" if parts else "no governed file changed"
    if drifted:
        headline += f"; {len(drifted)} value(s) differ from the template"

    table = [("governed", ", ".join(patterns))]
    if policy.stealth is not None:
        table.append(("policy", f"{policy.stealth / FILENAME}, outside the tree and unlisted"))

    return Result(
        name="amendments",
        purpose=PURPOSE,
        ok=True,
        headline=headline,
        findings=findings,
        table=table,
    )
