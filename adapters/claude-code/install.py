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
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parents[2]
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
SKILLS = sorted(p for p in (BUNDLE / "skills").iterdir() if (p / "SKILL.md").is_file())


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create the symlinks")
    parser.add_argument(
        "--all-rules",
        action="store_true",
        help="load every rule file each session instead of only the core page",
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

    print("\nskills will be invoked as:")
    print("  " + "  ".join(f"/{skill.name}" for skill in SKILLS))

    print("\nthe checks must be on PATH. Once, from the bundle:")
    print("  uv tool install --editable ./tools")
    print("then `harmos check` works from any directory, for any agent or skill.")

    if blocked:
        print("\nSomething is in the way. Nothing occupied is replaced; move it first.")

    if not args.apply:
        print("\nThis was a plan. Re-run with --apply to create the symlinks.")
        return 0

    for link, target in links:
        if state(link, target) != "create":
            continue
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
    print("\nLinked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
