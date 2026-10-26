"""One output shape for every check.

Each check returns a Result. Every Result says what the check is for, because a rule
whose purpose is invisible gets beaten rather than satisfied.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


@dataclass
class Finding:
    where: str
    what: str
    detail: str = ""
    kind: str = ""


@dataclass
class Result:
    name: str
    purpose: str
    ok: bool
    headline: str
    findings: list[Finding] = field(default_factory=list)
    table: list[tuple[str, str]] = field(default_factory=list)
    advice: str = ""

    def as_dict(self) -> dict:
        return {
            "check": self.name,
            "ok": self.ok,
            "purpose": self.purpose,
            "headline": self.headline,
            "table": [list(row) for row in self.table],
            "findings": [vars(f) for f in self.findings],
            "advice": self.advice,
        }


def passing(name: str, purpose: str, headline: str) -> Result:
    """A step with nothing to judge: it passes and says why."""
    return Result(name=name, purpose=purpose, ok=True, headline=headline)


def judged(name, purpose, findings, found, clean, advice="", table=(), within=None) -> Result:
    """A step judged by what it found: it fails on any finding, or, when `within` says
    whether its measures are under their limits, on that instead; its headline says
    which way it went."""
    ok = (not findings) if within is None else within
    return Result(
        name=name,
        purpose=purpose,
        ok=ok,
        headline=clean if ok else found,
        findings=findings,
        table=list(table),
        advice=advice,
    )


def render(result: Result, limit: int = 40) -> str:
    mark = "ok  " if result.ok else "FAIL"
    lines = [f"[{mark}] {result.name}: {result.headline}"]

    if result.table:
        width = max(len(row[0]) for row in result.table)
        lines += [f"         {row[0]:<{width}}  {row[1]}" for row in result.table]

    for finding in result.findings[:limit]:
        label = f" ({finding.kind})" if finding.kind else ""
        lines.append(f"         {finding.where}{label}  {finding.what}")
        if finding.detail:
            lines += [f"           | {line}" for line in finding.detail.splitlines()]

    hidden = len(result.findings) - limit
    if hidden > 0:
        lines.append(f"         ... {hidden} more")

    if not result.ok:
        lines.append(f"         why this check exists: {result.purpose}")
        if result.advice:
            lines.append(f"         what to do: {result.advice}")

    return "\n".join(lines)


def render_all(results: list[Result], as_json: bool) -> str:
    if as_json:
        return json.dumps([r.as_dict() for r in results], indent=2)
    return "\n".join(render(r) for r in results)
