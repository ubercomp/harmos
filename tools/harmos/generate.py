"""Generated regions: anything repeated is derived from one source, never retyped.

A region is delimited by a line containing `generated: <name>` and a line containing
`/generated`, in whatever comment syntax the host file uses. A spec in harmos.toml says
which files feed the region and how each one renders.

The rendering is a pure function of the source files and the spec, so running the
generator twice produces the same bytes. `check` compares without writing; `write`
writes. That split keeps the pre-commit gate read-only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fnmatch import fnmatch

from .report import Finding, Result
from .source import Blob

PURPOSE = (
    "repeated content that is retyped drifts, and keeping it in step by hand makes "
    "every addition a nonlocal edit"
)

OPEN = re.compile(r"generated:\s*([A-Za-z0-9._-]+)")
CLOSE = "/generated"
FENCE = "---"


class SpecError(Exception):
    pass


@dataclass
class Spec:
    name: str
    into: str
    source: str
    line: str
    header: list[str] = field(default_factory=list)
    footer: list[str] = field(default_factory=list)


def specs(cfg) -> list[Spec]:
    out = []
    for raw in cfg.generate:
        missing = {"name", "into", "source", "line"} - set(raw)
        if missing:
            raise SpecError(f"generate spec missing {sorted(missing)}: {raw}")
        out.append(
            Spec(
                name=raw["name"],
                into=raw["into"],
                source=raw["source"],
                line=raw["line"],
                header=list(raw.get("header", [])),
                footer=list(raw.get("footer", [])),
            )
        )
    return out


def frontmatter(data: bytes) -> dict[str, str]:
    text = data.decode("utf-8", "replace")
    lines = text.splitlines()
    if not lines or lines[0].strip() != FENCE:
        return {}
    out: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == FENCE:
            break
        if ":" not in line or line.startswith((" ", "\t")):
            continue
        key, value = line.split(":", 1)
        out[key.strip()] = value.strip().strip("\"'")
    return out


def fields(blob: Blob) -> dict[str, str]:
    parts = blob.path.split("/")
    stem = parts[-1].rsplit(".", 1)[0]
    meta = frontmatter(blob.data)
    return {
        "path": blob.path,
        "file": parts[-1],
        "stem": stem,
        "dir": parts[-2] if len(parts) > 1 else "",
        "name": meta.get("name", parts[-2] if parts[-1] == "SKILL.md" else stem),
        **meta,
    }


def render(spec: Spec, blobs: list[Blob]) -> list[str]:
    chosen = sorted((b for b in blobs if fnmatch(b.path, spec.source)), key=lambda b: b.path)
    if not chosen:
        raise SpecError(f"generate spec {spec.name!r} matched no files: {spec.source}")

    rows = []
    for blob in chosen:
        values = fields(blob)
        try:
            rows.append(spec.line.format(**values))
        except KeyError as exc:
            raise SpecError(
                f"{blob.path} has no {exc.args[0]!r} for generate spec {spec.name!r}"
            ) from exc
    return [*spec.header, *rows, *spec.footer]


def regions(text: str) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    open_name: str | None = None
    open_at = 0
    for index, line in enumerate(text.splitlines()):
        found = OPEN.search(line)
        if found and open_name is None:
            open_name, open_at = found.group(1), index
        elif CLOSE in line and open_name is not None:
            out[open_name] = (open_at, index)
            open_name = None
    return out


def substitute(text: str, spec: Spec, body: list[str]) -> str:
    lines = text.splitlines()
    found = regions(text).get(spec.name)
    if found is None:
        raise SpecError(f"{spec.into} has no region marked `generated: {spec.name}`")
    start, end = found
    trailing = "\n" if text.endswith("\n") else ""
    return "\n".join([*lines[: start + 1], *body, *lines[end:]]) + trailing


def proposed(cfg, blobs: list[Blob]) -> dict[str, tuple[str, str]]:
    by_path = {blob.path: blob for blob in blobs}
    before: dict[str, str] = {}
    after: dict[str, str] = {}
    for spec in specs(cfg):
        target = by_path.get(spec.into)
        if target is None:
            raise SpecError(f"generate spec {spec.name!r} targets missing file {spec.into}")
        if spec.into not in before:
            before[spec.into] = target.data.decode("utf-8")
            after[spec.into] = before[spec.into]
        after[spec.into] = substitute(after[spec.into], spec, render(spec, blobs))
    return {path: (before[path], after[path]) for path in before}


def run(cfg, blobs: list[Blob]) -> Result:
    if not cfg.generate:
        return Result(
            name="generate",
            purpose=PURPOSE,
            ok=True,
            headline="no generated regions declared",
        )

    try:
        plans = proposed(cfg, blobs)
    except SpecError as exc:
        return Result(
            name="generate",
            purpose=PURPOSE,
            ok=False,
            headline="a generate spec is wrong",
            findings=[Finding(where="harmos.toml", what=str(exc), kind="spec")],
            advice="fix the spec or the source file it names",
        )

    drifted = [path for path, (before, after) in plans.items() if before != after]
    return Result(
        name="generate",
        purpose=PURPOSE,
        ok=not drifted,
        headline=(
            f"{len(plans)} file(s) match their sources"
            if not drifted
            else f"{len(drifted)} file(s) out of date"
        ),
        findings=[Finding(where=path, what="generated region is stale") for path in drifted],
        table=[("specs", str(len(cfg.generate)))],
        advice="run `harmos generate`, then stage the result",
    )


def write(cfg, blobs: list[Blob]) -> list[str]:
    changed = []
    for path, (before, after) in proposed(cfg, blobs).items():
        if before == after:
            continue
        (cfg.root / path).write_text(after)
        changed.append(path)
    return changed
