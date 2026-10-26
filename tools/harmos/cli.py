"""harmos check, and each check on its own.

check is the gate the pre-commit hook runs. Running it by hand before proposing a
commit is the same gate at the point of decision, which is rules/70-feedback.md.
"""

from __future__ import annotations

import argparse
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
from .blobs import listing
from .policy import EXTERNAL, FILENAME, STEALTH, Policy, load, template
from .result import Result, render_all

STEPS = (
    "format",
    "lint",
    "test",
    "stealth",
    "generate",
    "links",
    "sources",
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


def inputs(args) -> tuple[Policy, list[blobs.Blob]]:
    root = root_of(args)
    policy = load(root)
    return policy, blobs.collect(root, policy, staged=args.staged)


def analysis(policy, blobs, name: str, scope: set[str] | None, staged: bool) -> Result:
    if name == "generate":
        return generate.run(policy, blobs)
    if name == "links":
        return links.run(policy, blobs, listing(policy.root, staged))
    if name == "sources":
        return sources.run(policy, blobs)
    if name == "guide":
        return guide.run(policy, blobs, staged=staged)
    if name == "exposition":
        return exposition.run(policy, blobs)
    if name == "description":
        return description.run(policy, blobs, staged=staged)
    if name == "amendments":
        return amendments.run(policy, staged=staged)
    if name == "stealth":
        return stealth.run(policy, blobs)
    if name == "budget":
        return budget.run(policy, blobs)
    if name == "clones":
        return clones.run(policy, blobs)
    if name == "vocabulary":
        return vocabulary.run(policy, blobs)
    if name == "dead":
        return dead.run(policy, blobs)
    return comments.run(policy, blobs, scope)


def hide(root: Path) -> int:
    """Put the policy and the hook under the git directory and point git at the hook,
    so the tree carries nothing. Refuses when the tree already has a policy."""
    if (root / FILENAME).is_file():
        print(f"{FILENAME} is in the tree; stealth is for a tree that must not carry it")
        return 1
    hidden = blobs.git_dir(root) / STEALTH
    hooks = hidden / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    file = hidden / FILENAME
    if not file.is_file():
        file.write_bytes(template(FILENAME))
    for name in ("pre-commit", "commit-msg"):
        hook = hooks / name
        hook.write_bytes(template(f"git-hooks/{name}"))
        hook.chmod(0o755)
    blobs.git(root, "config", "core.hooksPath", os.path.relpath(hooks, root))
    print(f"policy  {file}\nhooks   {hooks}\nhooksPath set; fill in [commands] in the policy")
    print(f"guide and design go beside it: {hidden / 'GUIDE.md'}, {hidden / 'DESIGN.md'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harmos", description=__doc__)
    parser.add_argument(
        "command",
        choices=["check", *STEPS, "policy", "where", "hide", "survey", "message"],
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
        policy = load(root_of(args))
        result = message.run(policy, Path(args.target).read_bytes().decode("utf-8", "replace"))
        print(render_all([result], args.json))
        return 0 if result.ok else 1

    if args.command == "hide":
        return hide(root_of(args))

    if args.command == "sources" and args.fetch:
        policy, collected = inputs(args)
        result = sources.run(policy, collected, download=args.fetch)
        print(render_all([result], args.json))
        return 0 if result.ok else 1

    if args.command == "survey":
        policy, collected = inputs(args)
        print(render_all([survey.run(policy, collected)], args.json))
        return 0

    if args.command == "generate" and args.write:
        policy, collected = inputs(args)
        changed = generate.write(policy, collected)
        print("\n".join(changed) if changed else "every generated region already matches")
        return 0

    policy = load(root_of(args))

    if args.command == "policy":
        rows = {k: v for k, v in vars(policy).items() if k != "root"}
        print(f"root = {policy.root}")
        for key, value in rows.items():
            print(f"{key} = {value}")
        return 0

    requested = STEPS if args.command == "check" else (args.command,)
    if policy.stealth is None:
        requested = tuple(step for step in requested if step != "stealth")
    external = [s for s in requested if s in EXTERNAL]
    internal = [s for s in requested if s not in EXTERNAL]

    results: list[Result] = []
    failed = False

    for step in external:
        result = commands.run(policy, step, args.staged)
        if result is None:
            continue
        results.append(result)
        if not result.ok:
            failed = True
            break

    if not failed and internal:
        policy, collected = inputs(args)
        scope = None if args.all or not args.staged else blobs.staged_paths(policy.root)
        for step in internal:
            result = analysis(policy, collected, step, scope, args.staged)
            results.append(result)
            failed = failed or not result.ok

    print(render_all(results, args.json))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
