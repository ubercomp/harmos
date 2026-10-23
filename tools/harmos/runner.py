"""Formatters, linters and tests: declared in harmos.toml, run here.

The hook stays two lines and the policy stays on one screen. A formatter that changes
a staged file fails the check, because the commit would not match what was reviewed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .report import Finding, Result
from .source import git, staged_paths

PURPOSE = {
    "format": "a commit whose formatting differs from the tree is a diff nobody reviewed",
    "lint": "the linter catches the mistakes that are not worth a human's attention",
    "test": "a broken commit makes bisect lie and makes going back land nowhere",
}


def digests(root: Path, paths: set[str]) -> dict[str, str]:
    out = {}
    for path in paths:
        full = root / path
        if full.is_file():
            out[path] = git(root, "hash-object", str(full)).strip()
    return out


def execute(root: Path, command: str) -> tuple[int, str]:
    done = subprocess.run(
        command,
        shell=True,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return done.returncode, (done.stdout + done.stderr).strip()


def run(cfg, step: str, staged: bool) -> Result | None:
    commands: list[str] = getattr(cfg, step)
    if not commands:
        return None

    before = digests(cfg.root, staged_paths(cfg.root)) if step == "format" else {}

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
        after = digests(cfg.root, set(before))
        changed = sorted(p for p in before if before[p] != after.get(p))
        for path in changed:
            findings.append(Finding(where=path, what="reformatted", kind="re-stage"))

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
