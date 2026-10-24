"""harmos check, and each check on its own.

check is the gate the pre-commit hook runs. Running it by hand before proposing a
commit is the same gate at the point of decision, which is rules/70-feedback.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import (
    amendments,
    blobs,
    budget,
    clones,
    commands,
    comments,
    config,
    dead,
    description,
    exposition,
    generate,
    guide,
    links,
    message,
    sources,
    stealth,
    survey,
    vocabulary,
)
from .result import Result, render_all

STEPS = (
    "format",
    "lint",
    "test",
    "stealth",
    "generate",
    "links",
    "guide",
    "description",
    "exposition",
    "comments",
    "clones",
    "vocabulary",
    "dead",
    "budget",
    "amendments",
)


def bundle() -> Path:
    """The repository this package is installed from, which is where the rules and the
    skills are; from any other install `harmos where` has nothing to point at."""
    root = Path(__file__).resolve().parents[2]
    if not (root / "rules").is_dir():
        raise SystemExit(f"harmos where: {root} has no rules/; install editable from tools/")
    return root


def root_of(args) -> Path:
    return blobs.repo_root(Path(args.path).resolve() if args.path else None)


def load(args) -> tuple[config.Config, list[blobs.Blob]]:
    root = root_of(args)
    cfg = config.load(root)
    return cfg, blobs.collect(root, cfg, staged=args.staged)


def analysis(cfg, blobs, name: str, scope: set[str] | None, staged: bool) -> Result:
    if name == "generate":
        return generate.run(cfg, blobs)
    if name == "links":
        return links.run(cfg, blobs)
    if name == "guide":
        return guide.run(cfg, blobs, staged=staged)
    if name == "exposition":
        return exposition.run(cfg, blobs)
    if name == "description":
        return description.run(cfg, blobs, staged=staged)
    if name == "amendments":
        return amendments.run(cfg, staged=staged)
    if name == "stealth":
        return stealth.run(cfg, blobs)
    if name == "budget":
        return budget.run(cfg, blobs)
    if name == "clones":
        return clones.run(cfg, blobs)
    if name == "vocabulary":
        return vocabulary.run(cfg, blobs)
    if name == "dead":
        return dead.run(cfg, blobs)
    return comments.run(cfg, blobs, scope)


def hide(root: Path) -> int:
    """Put the policy and the hook under the git directory and point git at the hook,
    so the tree carries nothing. Refuses when the tree already has a policy."""
    if (root / config.FILENAME).is_file():
        print(f"{config.FILENAME} is in the tree; stealth is for a tree that must not carry it")
        return 1
    hidden = blobs.git_dir(root) / config.STEALTH
    hooks = hidden / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    policy = hidden / config.FILENAME
    if not policy.is_file():
        policy.write_bytes(config.template(config.FILENAME))
    for name in ("pre-commit", "commit-msg"):
        hook = hooks / name
        hook.write_bytes(config.template(f"git-hooks/{name}"))
        hook.chmod(0o755)
    blobs.git(root, "config", "core.hooksPath", os.path.relpath(hooks, root))
    print(f"policy  {policy}\nhooks   {hooks}\nhooksPath set; fill in [commands] in the policy")
    print(f"guide and design go beside it: {hidden / 'GUIDE.md'}, {hidden / 'DESIGN.md'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harmos", description=__doc__)
    parser.add_argument(
        "command",
        choices=["check", *STEPS, "config", "where", "sources", "hide", "survey", "message"],
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="with the message command, the file git hands to the commit-msg hook",
    )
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
        print(bundle())
        return 0

    if args.command == "message":
        cfg = config.load(root_of(args))
        result = message.run(cfg, Path(args.target).read_bytes().decode("utf-8", "replace"))
        print(render_all([result], args.json))
        return 0 if result.ok else 1

    if args.command == "hide":
        return hide(root_of(args))

    if args.command == "sources":
        cfg, collected = load(args)
        result = sources.run(cfg, collected, download=args.fetch)
        print(render_all([result], args.json))
        return 0 if result.ok else 1

    if args.command == "survey":
        cfg, collected = load(args)
        report = survey.run(cfg, collected)
        print(json.dumps(report, indent=2) if args.json else survey.render(report))
        return 0

    if args.command == "generate" and args.write:
        cfg, collected = load(args)
        changed = generate.write(cfg, collected)
        print("\n".join(changed) if changed else "every generated region already matches")
        return 0

    cfg = config.load(root_of(args))

    if args.command == "config":
        rows = {k: v for k, v in vars(cfg).items() if k != "root"}
        print(f"root = {cfg.root}")
        for key, value in rows.items():
            print(f"{key} = {value}")
        return 0

    requested = STEPS if args.command == "check" else (args.command,)
    if cfg.stealth is None:
        requested = tuple(step for step in requested if step != "stealth")
    external = [s for s in requested if s in config.EXTERNAL]
    internal = [s for s in requested if s not in config.EXTERNAL]

    results: list[Result] = []
    failed = False

    for step in external:
        result = commands.run(cfg, step, args.staged)
        if result is None:
            continue
        results.append(result)
        if not result.ok:
            failed = True
            break

    if not failed and internal:
        cfg, collected = load(args)
        scope = None if args.all or not args.staged else blobs.staged_paths(cfg.root)
        for step in internal:
            result = analysis(cfg, collected, step, scope, args.staged)
            results.append(result)
            failed = failed or not result.ok

    print(render_all(results, args.json))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
