#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Flatten the rules into one file for agents that read a single instructions file.

Writes AGENTS.md by default. The rules are the source; this is a build artifact, so
regenerate it rather than editing it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parents[2]

HEADER = """<!-- Generated from {count} files in {source}. Do not edit; regenerate. -->

# Working rules

These rules govern how this repository is changed. The reasoning behind them is in
PRINCIPLES.md in the bundle, which is not reproduced here.

The checks referenced below run with:

    uv run --project "$META_AGENT/tools" harmos check

"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="AGENTS.md")
    parser.add_argument("--skills", action="store_true", help="append skill summaries")
    parser.add_argument(
        "--core",
        action="store_true",
        help="only the one-page core, for agents with a small instructions budget",
    )
    args = parser.parse_args()

    rules = BUNDLE / "rules"
    files = [rules / "00-core.md"] if args.core else sorted(rules.glob("*.md"))
    if not files:
        print("no rules found", file=sys.stderr)
        return 1

    parts = [HEADER.format(count=len(files), source=BUNDLE / "rules")]
    for path in files:
        body = path.read_text().strip()
        parts.append(body.replace("\n# ", "\n## ", 1) if body.startswith("# ") else body)

    if args.skills:
        parts.append("# Procedures\n")
        for skill in sorted((BUNDLE / "skills").iterdir()):
            source = skill / "SKILL.md"
            if not source.is_file():
                continue
            text = source.read_text()
            summary = ""
            for line in text.splitlines():
                if line.startswith("description:"):
                    summary = line.split(":", 1)[1].strip()
                    break
            parts.append(f"## {skill.name}\n\n{summary}\n\nFull text: `{source}`")

    out = Path(args.out)
    out.write_text("\n\n---\n\n".join(parts) + "\n")
    print(f"wrote {out} from {len(files)} rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
