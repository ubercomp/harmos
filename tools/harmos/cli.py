"""harmos check, and each check on its own.

check is the gate the pre-commit hook runs. Running it by hand before proposing a
commit is the same gate at the point of decision, which is rules/70-feedback.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import (
    amendments,
    budget,
    clones,
    comments,
    config,
    generate,
    guide,
    links,
    runner,
    source,
    sources,
)
from .report import Result, render_all

STEPS = (
    "format",
    "lint",
    "test",
    "generate",
    "links",
    "guide",
    "comments",
    "clones",
    "budget",
    "amendments",
)

BUNDLE = Path(__file__).resolve().parents[2]


def load(args) -> tuple[config.Config, list[source.Blob]]:
    root = source.repo_root(Path(args.path).resolve() if args.path else None)
    cfg = config.load(root)
    blobs = source.collect(root, cfg, staged=args.staged)
    return cfg, blobs


def analysis(cfg, blobs, name: str, scope: set[str] | None, staged: bool) -> Result:
    if name == "generate":
        return generate.run(cfg, blobs)
    if name == "links":
        return links.run(cfg, blobs)
    if name == "guide":
        return guide.run(cfg, blobs, staged=staged)
    if name == "amendments":
        return amendments.run(cfg, staged=staged)
    if name == "budget":
        return budget.run(cfg, blobs)
    if name == "clones":
        return clones.run(cfg, blobs)
    return comments.run(cfg, blobs, scope)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harmos", description=__doc__)
    parser.add_argument("command", choices=["check", *STEPS, "config", "where", "sources"])
    parser.add_argument("--path", default=None, help="start directory, default cwd")
    parser.add_argument(
        "--staged",
        action="store_true",
        help="measure the git index, which is the commit being made",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="audit comments everywhere, not only in changed files",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="with the generate command, rewrite stale regions instead of reporting them",
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="with the sources command, download what is missing",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "where":
        print(BUNDLE)
        return 0

    if args.command == "sources":
        cfg = config.load(source.repo_root(Path(args.path).resolve() if args.path else None))
        result = sources.run(cfg, download=args.fetch)
        print(render_all([result], args.json))
        return 0 if result.ok else 1

    if args.command == "generate" and args.write:
        cfg, blobs = load(args)
        changed = generate.write(cfg, blobs)
        print("\n".join(changed) if changed else "every generated region already matches")
        return 0

    cfg = config.load(source.repo_root(Path(args.path).resolve() if args.path else None))

    if args.command == "config":
        rows = {k: v for k, v in vars(cfg).items() if k != "root"}
        print(f"root = {cfg.root}")
        for key, value in rows.items():
            print(f"{key} = {value}")
        return 0

    requested = STEPS if args.command == "check" else (args.command,)
    external = [s for s in requested if s in runner.PURPOSE]
    internal = [s for s in requested if s not in runner.PURPOSE]

    results: list[Result] = []
    failed = False

    for step in external:
        result = runner.run(cfg, step, args.staged)
        if result is None:
            continue
        results.append(result)
        if not result.ok:
            failed = True
            break

    if not failed and internal:
        cfg, blobs = load(args)
        scope = None if args.all or not args.staged else source.staged_paths(cfg.root)
        for step in internal:
            result = analysis(cfg, blobs, step, scope, args.staged)
            results.append(result)
            failed = failed or not result.ok

    print(render_all(results, args.json))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
