"""Formatters, linters and tests: declared in harmos.toml, run here.

The hook stays two lines and the policy stays on one screen. The format step judges
the commit being made: after the formatter runs, every staged path must match its
index blob. That catches a staged file the formatter changed and a file whose working
copy differs from what is staged, since neither is a commit that was reviewed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .report import Finding, Result
from .source import digests, index_entries, staged_paths, worktree_paths

PURPOSE = {
    "format": "a commit whose formatting differs from the tree is a diff nobody reviewed",
    "lint": "the linter catches the mistakes that are not worth a human's attention",
    "test": "a broken commit makes bisect lie and makes going back land nowhere",
}


def execute(root: Path, command: str) -> tuple[int, str]:
    done = subprocess.run(
        command,
        shell=True,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return done.returncode, (done.stdout + done.stderr).strip()


def reference(root: Path, paths: list[str], staged: bool) -> dict[str, str]:
    if staged:
        wanted = set(paths)
        return {path: sha for path, sha in index_entries(root) if path in wanted}
    return digests(root, paths)


def run(cfg, step: str, staged: bool) -> Result | None:
    commands: list[str] = getattr(cfg, step)
    if not commands:
        return None

    paths: list[str] = []
    expected: dict[str, str] = {}
    if step == "format":
        paths = sorted(staged_paths(cfg.root)) if staged else worktree_paths(cfg.root)
        expected = reference(cfg.root, paths, staged)

    findings: list[Finding] = []
    for command in commands:
        code, output = execute(cfg.root, command)
        if code != 0:
            findings.append(
                Finding(
                    where=command,
                    what=f"exit {code}",
                    detail="\n".join(output.splitlines()[-25:]),
                    kind="failed",
                )
            )
            break

    if step == "format" and not findings:
        actual = digests(cfg.root, paths)
        what = "differs from the index after formatting" if staged else "reformatted"
        for path in paths:
            if expected.get(path) != actual.get(path):
                findings.append(Finding(where=path, what=what, kind="re-stage"))

    ok = not findings
    headline = f"{len(commands)} command(s) passed" if ok else findings[0].where

    return Result(
        name=step,
        purpose=PURPOSE.get(step, step),
        ok=ok,
        headline=headline,
        findings=findings,
        advice=(
            "git add the reformatted files and commit again"
            if step == "format"
            else "fix the cause, then run harmos check again"
        ),
    )
