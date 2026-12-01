#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Link the bundle into Claude Code. Prints a plan; changes nothing without --apply.

One symlink per skill and one for the rules:

    ~/.claude/skills/harmos-<skill>  -> <bundle>/skills/harmos-<skill>
    ~/.claude/rules/harmos-core.md   -> <bundle>/rules/00-core.md

Claude Code names a skill after its directory entry under `~/.claude/skills/` and does
not look inside subdirectories, so each skill is linked flat and carries the `harmos-`
prefix in its own name. Two bundles with different prefixes cannot collide. Only the
one-page core rule file is always on; the rest are read on demand, which keeps two
bundles from filling the context between them.

Symlinks rather than copies, so editing the repository is the only way to change
behaviour and git history is the provenance.

The rules that govern an action rather than a file's content, which no gate can see,
become permission rules in `settings.json`: what the rules allow only when the user asks
is `ask`, so Claude Code stops for approval, and what they never allow is `deny`. A rule
matches the command as written, after a compound command is split, so `git -C dir push`
needs one of its own and a program run through `sh -c` escapes them all; they catch an
agent's drift, not an adversary. Rules are only added, never removed or reordered.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parents[2]
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
SETTINGS = CLAUDE / "settings.json"
SKILLS = sorted(p for p in (BUNDLE / "skills").iterdir() if (p / "SKILL.md").is_file())
PERMISSIONS = {
    "ask": [
        "Bash(git commit *)",
        "Bash(git -C * commit *)",
        "Bash(git push *)",
        "Bash(git -C * push *)",
        "Bash(git tag *)",
        "Bash(gh pr create *)",
        "Bash(gh release create *)",
        "Bash(uv publish *)",
        "Bash(pnpm publish *)",
        "Bash(npm publish *)",
        "Bash(cargo publish *)",
    ],
    "deny": [
        "Bash(git commit *--no-verify*)",
        "Bash(git commit -n *)",
        "Bash(git push *--no-verify*)",
    ],
}


def plan(all_rules: bool) -> list[tuple[Path, Path]]:
    links = [(CLAUDE / "skills" / skill.name, skill) for skill in SKILLS]
    if all_rules:
        links.append((CLAUDE / "rules" / "harmos", BUNDLE / "rules"))
    else:
        links.append(
            (CLAUDE / "rules" / "harmos-core.md", BUNDLE / "rules" / "00-core.md")
        )
    return links


def state(link: Path, target: Path) -> str:
    if link.is_symlink():
        if link.resolve() == target.resolve():
            return "already linked"
        return f"OCCUPIED by {link.resolve()}, left alone"
    if link.exists():
        return "OCCUPIED by a real file or directory, left alone"
    return "create"


def grant(settings: dict) -> list[tuple[str, str]]:
    """Add to `settings` each permission rule it lacks, and return those added."""
    held = settings.setdefault("permissions", {})
    added = []
    for kind, rules in PERMISSIONS.items():
        for rule in rules:
            if rule not in held.get(kind, []):
                held.setdefault(kind, []).append(rule)
                added.append((kind, rule))
    return added


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true", help="create the symlinks and add the permission rules"
    )
    parser.add_argument(
        "--all-rules",
        action="store_true",
        help="load every rule file each session instead of only the core page",
    )
    parser.add_argument(
        "--no-permissions",
        action="store_true",
        help=f"leave {SETTINGS.name} alone and add no permission rules",
    )
    args = parser.parse_args()

    links = plan(args.all_rules)
    width = max(len(str(link)) for link, _ in links)
    blocked = False

    print(f"bundle: {BUNDLE}")
    print(f"config: {CLAUDE}\n")
    for link, target in links:
        status = state(link, target)
        blocked = blocked or status.startswith("OCCUPIED")
        print(f"  {link!s:<{width}}  {status}")

    settings, added = {}, []
    if not args.no_permissions:
        try:
            settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        except json.JSONDecodeError as error:
            print(f"\n{SETTINGS} is not plain JSON ({error}); add these by hand:")
            settings = None
        added = grant(settings if settings is not None else {})
        print(f"\npermission rules for {SETTINGS}:")
        for kind, rule in added:
            print(f"  {kind:<4}  {rule}")
        if not added:
            print("  all present")

    print("\nskills will be invoked as:")
    print("  " + "  ".join(f"/{skill.name}" for skill in SKILLS))

    print("\nthe checks must be on PATH. Once, from the bundle:")
    print("  uv tool install --editable ./tools")
    print("then `harmos check` works from any directory, for any agent or skill.")

    if blocked:
        print("\nSomething is in the way. Nothing occupied is replaced; move it first.")

    if not args.apply:
        print("\nThis was a plan. Re-run with --apply to create the links and add the rules.")
        return 0

    for link, target in links:
        if state(link, target) != "create":
            continue
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
    print("\nLinked.")
    if settings is not None and added:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
        print(f"Added {len(added)} permission rule(s) to {SETTINGS}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
