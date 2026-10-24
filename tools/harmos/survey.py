"""A survey of an existing system, taken before it is brought under the rules.

The check that measures without judging: what the gate measures and three things it
does not, where the lines are by directory, the import graph with its cycles, its
orphans, the files most depended on and a reading order derived from it, and which
declared dependencies the code barely uses. It returns the one result shape, always
passing, with each section a finding whose detail lists its members. The adopt skill
turns the survey into a plan, and the baseline it proposes is the gate the untouched
system can pass.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import Counter, defaultdict
from dataclasses import replace

from . import clones, comments, guide, lang
from .blobs import Blob, Kind
from .budget import measure
from .policy import MANIFESTS
from .result import Finding, Result

PURPOSE = (
    "a system adopted without a measurement gets a gate it cannot pass, or one set low "
    "enough to flatter it, and neither is run"
)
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
GRAPHED = frozenset({"python", "typescript", "tsx", "javascript", "rust"})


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
    crates = guide.crate_edges(blobs)
    return {
        blob.path: guide.read_after(blob, present, crates)
        for blob in blobs
        if blob.kind in CODE and blob.language in GRAPHED
    }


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


def names_for(library: str, text: str) -> re.Pattern | None:
    """The words a file uses for a library: its name, the alias it is imported as, and
    each name imported from it; None when the file never imports it."""
    stem = re.escape(library)
    words = {library} if re.search(rf"^\s*import\s+{stem}\b", text, re.MULTILINE) else set()
    words |= set(re.findall(rf"^\s*import\s+{stem}(?:\.\w+)*\s+as\s+(\w+)", text, re.MULTILINE))
    for clause in re.findall(
        rf"^\s*from\s+{stem}(?:\.\w+)*\s+import\s+([^\n]+)", text, re.MULTILINE
    ):
        for item in clause.strip("()").split(","):
            words.add(item.strip().split(" as ")[-1].strip())
    words.discard("")
    return (
        re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(words))) + r")\b") if words else None
    )


def layered(blobs: list[Blob], libraries: list[str]) -> list[dict]:
    """For each code file that names a library the policy lists as a layer, the share of
    its module-level definitions that never name it: pure functions living inside a
    window or a server module, which rules/45-layer-order.md says are their own row."""
    out = []
    for blob in blobs:
        if blob.kind not in CODE or blob.tree is None:
            continue
        text = blob.data.decode("utf-8", "replace")
        for library in libraries:
            spoken = names_for(library, text)
            if not spoken:
                continue
            items = [n for n in lang.definitions(blob.tree) if lang.is_definition(n)]
            pure = [
                n.child_by_field_name("name").text.decode()
                for n in items
                if n.child_by_field_name("name") is not None
                and not spoken.search(n.text.decode("utf-8", "replace"))
            ]
            if len(items) >= 2 and len(pure) * 2 > len(items):
                out.append(
                    {"path": blob.path, "library": library, "pure": pure, "total": len(items)}
                )
    return out


def run(policy, blobs: list[Blob]) -> Result:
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

    audit = comments.run(policy, blobs)
    at_default = clones.run(policy, blobs)
    at_half = clones.run(
        replace(policy, clone_min_nodes=max(policy.clone_min_nodes // 2, 8)), blobs
    )

    graph = edges(blobs)
    fan_in: Counter[str] = Counter(t for targets in graph.values() for t in targets)
    orphans = sorted(n for n in graph if not fan_in[n] and not ENTRY.search(n))
    loops = cycles(graph)
    declared_deps = dependencies(blobs)
    baseline = {
        "budget.lines": max(policy.lines, -(-counted // 1000) * 1000),
        "comments.max_spurious": len(audit.findings),
        "clones.max_groups": len(at_default.findings),
    }

    table = [
        *((name, str(n)) for name, n in by_language.most_common()),
        ("--- meaning", str(counted)),
        ("--- data (uncounted)", str(data)),
        *((f"in {name}", str(n)) for name, n in by_directory.most_common(12)),
        ("comments ratio", dict(audit.table)["ratio"]),
        ("comments spurious", str(len(audit.findings))),
        ("clone groups at the default", str(len(at_default.findings))),
        ("clone groups at half", str(len(at_half.findings))),
        (
            "import graph",
            f"{len(graph)} files, {sum(len(t) for t in graph.values())} edges, "
            f"{', '.join(sorted(GRAPHED))}",
        ),
        *((path, f"{n} dependents") for path, n in fan_in.most_common(10)),
        *((key, str(value)) for key, value in baseline.items()),
    ]

    findings: list[Finding] = []
    if at_half.findings:
        largest = "\n".join(f"{f.where}: {f.what}" for f in at_half.findings[:5])
        what = f"{len(at_half.findings)} group(s), largest first"
        findings.append(Finding("clones at half the threshold", what, largest, kind="clone"))
    if loops:
        what = f"{len(loops)} set(s) of files that import each other"
        findings.append(Finding("cycles", what, "\n".join(" <-> ".join(c) for c in loops), "cycle"))
    if orphans:
        what = f"{len(orphans)} file(s) nothing imports and no entry point names"
        findings.append(Finding("orphans", what, "\n".join(orphans), kind="orphan"))
    for verdict in ("unmatched", "one file", "used"):
        rows = [d for d in declared_deps if d["verdict"] == verdict]
        if rows:
            detail = "\n".join(
                f"{d['name']}  {len(d['files'])} file(s), declared in {', '.join(d['manifests'])}"
                for d in rows
            )
            findings.append(Finding(verdict, f"{len(rows)} declared", detail, "dependency"))
    for hint in layered(blobs, policy.survey_layers):
        what = (
            f"names {hint['library']}; {len(hint['pure'])} of {hint['total']} definitions never do"
        )
        findings.append(Finding(hint["path"], what, ", ".join(hint["pure"][:6]), kind="layer"))
    listed = "\n".join(f"- `{path}`" for path in order(graph))
    findings.append(Finding("reading order", "to start the guide from", listed, kind="order"))

    settings = ", ".join(f"{key} = {value}" for key, value in baseline.items())
    return Result(
        name="survey",
        purpose=PURPOSE,
        ok=True,
        headline=f"{counted} lines of meaning; baseline {settings}",
        findings=findings,
        table=table,
    )
