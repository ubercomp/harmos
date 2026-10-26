"""Formatters, linters and tests: declared in harmos.toml as commands, run here.

The hook stays two lines and the policy stays on one screen. A command runs when a
measured path matches its condition, or always when it has none, and it has a deadline,
because a gate that can hang is a gate nobody runs. The format step judges the commit
being made: after the formatter runs, every staged path must match its index blob.
That catches a staged file the formatter changed and a file whose working copy differs
from what is staged, since neither is a commit that was reviewed. A file the formatter
changed outside the index is named in the table, so the gate never rewrites the tree in
silence.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .blobs import digests, index_entries, matches, staged_paths, worktree_paths
from .policy import Command
from .result import Finding, Result, judged

PURPOSES = {
    "format": "a commit whose formatting differs from the tree is a diff nobody reviewed",
    "lint": "the linter catches the mistakes that are not worth a human's attention",
    "test": "a broken commit makes bisect lie and makes going back land nowhere",
}


def execute(root: Path, command: Command) -> tuple[int | None, str]:
    """Exit code and output, or None when the command exceeded its deadline."""
    try:
        done = subprocess.run(
            command.run,
            shell=True,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=command.deadline,
        )
    except subprocess.TimeoutExpired:
        return None, ""
    return done.returncode, (done.stdout + done.stderr).strip()


def reference(root: Path, paths: list[str], staged: bool) -> dict[str, str]:
    if staged:
        wanted = set(paths)
        return {path: sha for path, sha in index_entries(root) if path in wanted}
    return digests(root, paths)


def due(command: Command, measured: list[str]) -> bool:
    return not command.when or any(matches(path, list(command.when)) for path in measured)


def run(policy, step: str, staged: bool) -> Result | None:
    commands = policy.commands[step]
    if not commands:
        return None

    paths = sorted(staged_paths(policy.root)) if staged else worktree_paths(policy.root)
    everything = worktree_paths(policy.root) if staged else paths
    expected = reference(policy.root, paths, staged) if step == "format" else {}
    before = digests(policy.root, everything) if step == "format" and staged else {}

    failures: list[Finding] = []
    skipped: list[tuple[str, str]] = []
    ran = 0
    for command in commands:
        if not due(command, paths):
            skipped.append(
                (command.run, "skipped, no measured path matches " + ", ".join(command.when))
            )
            continue
        ran += 1
        code, output = execute(policy.root, command)
        if code is None:
            what = f"exceeded its deadline of {command.deadline} s"
            failures.append(Finding(where=command.run, what=what, kind="deadline"))
            break
        if code != 0:
            detail = "\n".join(output.splitlines()[-25:])
            failures.append(
                Finding(where=command.run, what=f"exit {code}", detail=detail, kind="failed")
            )
            break

    rows = list(skipped)
    if step == "format" and not failures:
        actual = digests(policy.root, everything)
        what = "differs from the index after formatting" if staged else "reformatted"
        for path in paths:
            if expected.get(path) != actual.get(path):
                failures.append(Finding(where=path, what=what, kind="re-stage"))
        rows += [
            (path, "reformatted, not staged")
            for path in everything
            if path not in paths and before.get(path) != actual.get(path)
        ]

    passed = f"{ran} command(s) passed" + (f", {len(skipped)} skipped" if skipped else "")
    return judged(
        step,
        PURPOSES.get(step, step),
        failures,
        failures[0].where if failures else "",
        passed,
        "git add the reformatted files and commit again"
        if step == "format"
        else "fix the cause, then run harmos check again",
        table=rows,
    )
