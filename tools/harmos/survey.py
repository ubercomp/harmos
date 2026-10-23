"""A survey of an existing system, taken before it is brought under the rules.

Measures what the checks measure and three things they do not: where the lines are,
by directory; the import graph, with its cycles, its orphans, the files most depended
on, and a reading order derived from it; and which declared dependencies the code
barely uses. The adopt skill turns the survey into a plan, and the baseline it proposes
is the gate the untouched system can pass.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import Counter, defaultdict
from dataclasses import replace

from . import clones, comments, guide
from .budget import measure
from .config import MANIFESTS
from .source import Blob, Kind

CODE = frozenset({Kind.CODE, Kind.OPTIMIZATION})
ENTRY = re.compile(
    r"(^|/)(main|cli|app|index|server|__main__|__init__|lib|mod)\.[a-z]+$"
    r"|(^|/)(scripts|bin|examples|benches|tools)/"
)
PYTHON_IMPORT = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", re.MULTILINE)
SCRIPT_IMPORT = re.compile(r"""(?:from\s+|require\(\s*|import\s+)['"]([^'"./][^'"]*)['"]""")
RUST_USE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:use|extern\s+crate)\s+(?:::)?([A-Za-z_]\w*)", re.M
)
RUST_PATH = re.compile(r"\b([A-Za-z_]\w*)::")
RUST_ATTRIBUTE = re.compile(r"#!?\[\s*([A-Za-z_]\w*)")
GRAPHED = frozenset({"python", "typescript", "tsx", "javascript"})


def normal(name: str) -> str:
    return name.lower().replace("-", "_")


def declared(blob: Blob) -> list[str]:
    name = blob.path.rsplit("/", 1)[-1]
    text = blob.data.decode("utf-8", "replace")
    if name == "pyproject.toml":
        project = tomllib.loads(text).get("project", {})
        specs = [*project.get("dependencies", [])]
        for group in project.get("optional-dependencies", {}).values():
            specs.extend(group)
        return [m.group(0) for m in (re.match(r"[A-Za-z0-9_.-]+", s) for s in specs) if m]
    if name == "package.json":
        raw = json.loads(text)
        return [*raw.get("dependencies", {}), *raw.get("devDependencies", {})]
    raw = tomllib.loads(text)
    return [*raw.get("dependencies", {}), *raw.get("dev-dependencies", {})]


def roots(blob: Blob) -> set[str]:
    text = blob.data.decode("utf-8", "replace")
    if blob.language == "python":
        return set(PYTHON_IMPORT.findall(text))
    if blob.language in {"typescript", "tsx", "javascript"}:
        found = SCRIPT_IMPORT.findall(text)
        return {"/".join(f.split("/")[:2]) if f.startswith("@") else f.split("/")[0] for f in found}
    if blob.language == "rust":
        return {*RUST_USE.findall(text), *RUST_PATH.findall(text), *RUST_ATTRIBUTE.findall(text)}
    return set()


def dependencies(blobs: list[Blob]) -> list[dict]:
    users: dict[str, set[str]] = defaultdict(set)
    for blob in blobs:
        if blob.kind in CODE:
            for root in roots(blob):
                users[normal(root)].add(blob.path)
    declared_in: dict[str, dict] = {}
    for manifest in blobs:
        if manifest.path.rsplit("/", 1)[-1] not in MANIFESTS:
            continue
        for name in declared(manifest):
            entry = declared_in.setdefault(normal(name), {"name": name, "manifests": []})
            entry["manifests"].append(manifest.path)
    out = []
    for key, entry in sorted(declared_in.items()):
        files = sorted(users.get(key, set()))
        verdict = "unmatched" if not files else ("one file" if len(files) == 1 else "used")
        out.append({**entry, "files": files, "verdict": verdict})
    return out


def edges(blobs: list[Blob]) -> dict[str, set[str]]:
    present = {blob.path for blob in blobs}
    out: dict[str, set[str]] = {}
    for blob in blobs:
        if blob.kind not in CODE or blob.language not in GRAPHED:
            continue
        targets = {guide.resolve(stem, present) for stem in guide.import_targets(blob)}
        out[blob.path] = {t for t in targets if t and t != blob.path}
    return out


def cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Strongly connected components of two or more files, by Tarjan's walk."""
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 10 * len(graph) + 1000))
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    out: list[list[str]] = []

    def strong(node: str) -> None:
        index[node] = low[node] = len(index)
        stack.append(node)
        for target in sorted(graph.get(node, ())):
            if target not in index:
                strong(target)
                low[node] = min(low[node], low[target])
            elif target in stack:
                low[node] = min(low[node], index[target])
        if low[node] == index[node]:
            component = []
            while True:
                member = stack.pop()
                component.append(member)
                if member == node:
                    break
            if len(component) > 1:
                out.append(sorted(component))

    for node in sorted(graph):
        if node not in index:
            strong(node)
    return out


def order(graph: dict[str, set[str]]) -> list[str]:
    """A reading order: every file after the files it imports, ties by path, and a
    cycle broken at its first path."""
    remaining = {node: set(targets) for node, targets in graph.items()}
    done: list[str] = []
    while remaining:
        ready = sorted(
            node for node, targets in remaining.items() if not targets & remaining.keys()
        )
        for node in ready or [min(remaining)]:
            done.append(node)
            del remaining[node]
    return done


def run(cfg, blobs: list[Blob]) -> dict:
    by_language: Counter[str] = Counter()
    by_directory: Counter[str] = Counter()
    counted = data = 0
    for blob in blobs:
        count = measure(blob)
        if blob.kind in CODE or blob.kind is Kind.DOC:
            counted += count.meaning
        if blob.kind is Kind.DATA:
            data += count.meaning
        if blob.kind in CODE:
            by_language[count.language] += count.meaning
            by_directory["/".join(blob.path.split("/")[:-1][:2]) or "."] += count.meaning

    audit = comments.run(cfg, blobs)
    at_default = clones.run(cfg, blobs)
    at_half = clones.run(replace(cfg, clone_min_nodes=max(cfg.clone_min_nodes // 2, 8)), blobs)

    graph = edges(blobs)
    fan_in: Counter[str] = Counter(t for targets in graph.values() for t in targets)
    orphans = sorted(n for n in graph if not fan_in[n] and not ENTRY.search(n))

    return {
        "lines": {
            "counted": counted,
            "data": data,
            "by_language": dict(by_language.most_common()),
            "by_directory": by_directory.most_common(12),
        },
        "comments": {"ratio": dict(audit.table)["ratio"], "spurious": len(audit.findings)},
        "clones": {
            "at_default": len(at_default.findings),
            "at_half": len(at_half.findings),
            "largest": [f"{f.where}: {f.what}" for f in at_half.findings[:5]],
        },
        "graph": {
            "languages": ", ".join(sorted(GRAPHED)),
            "files": len(graph),
            "edges": sum(len(t) for t in graph.values()),
            "cycles": cycles(graph),
            "orphans": orphans,
            "fan_in": fan_in.most_common(10),
        },
        "order": order(graph),
        "dependencies": dependencies(blobs),
        "baseline": {
            "budget.lines": max(cfg.lines, -(-counted // 1000) * 1000),
            "comments.max_spurious": len(audit.findings),
            "clones.max_groups": len(at_default.findings),
        },
    }


def render(report: dict) -> str:
    lines = [f"lines of meaning  {report['lines']['counted']}"]
    lines += [f"  {name:<28} {count}" for name, count in report["lines"]["by_language"].items()]
    lines.append("by directory")
    lines += [f"  {name:<28} {count}" for name, count in report["lines"]["by_directory"]]
    lines.append(f"data, uncounted  {report['lines']['data']}")
    lines.append(
        f"comments  ratio {report['comments']['ratio']}, spurious {report['comments']['spurious']}"
    )
    clone = report["clones"]
    lines.append(
        f"clones  {clone['at_default']} group(s) at the default, {clone['at_half']} at half"
    )
    lines += [f"  {entry}" for entry in clone["largest"]]
    graph = report["graph"]
    lines.append(
        f"import graph ({graph['languages']})  {graph['files']} files, {graph['edges']} edges"
    )
    lines.append(f"  cycles  {len(graph['cycles'])}")
    lines += [f"    {' <-> '.join(cycle)}" for cycle in graph["cycles"][:10]]
    lines.append(f"  orphans  {len(graph['orphans'])}")
    lines += [f"    {path}" for path in graph["orphans"][:20]]
    lines.append("  most depended on")
    lines += [f"    {path:<40} {count}" for path, count in graph["fan_in"]]
    lines.append("dependencies")
    for dep in report["dependencies"]:
        lines.append(
            f"  {dep['verdict']:<10} {dep['name']:<28} {len(dep['files'])} file(s), "
            f"declared in {len(dep['manifests'])} manifest(s)"
        )
    lines.append("baseline for the policy")
    lines += [f"  {key} = {value}" for key, value in report["baseline"].items()]
    lines.append("reading order, to start the guide from")
    lines += [f"  - `{path}`" for path in report["order"]]
    return "\n".join(lines)
