"""A definition nothing reaches.

rules/30-budget.md: tests are the oracle and not the system, so a definition only a test
reaches is budget spent on nothing the system does. A module-level name that no code
blob names anywhere but its own binding is dead. The roots that are reached from
outside the code are not: a console script's entry, a dunder, a name in `__all__`, and
whatever the policy lists under `dead.roots`, which is where a library's public surface
goes. A function reached only through a registry or a decorator carries an allowance.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter

from . import lang
from .blobs import Blob, Kind
from .config import MANIFESTS, granted
from .result import Finding, Result, judged

PURPOSE = (
    "a definition only a test reaches, or nothing reaches, is budget spent on nothing "
    "the system does, and the next reader will keep it alive out of caution"
)
KINDS = frozenset({Kind.CODE, Kind.OPTIMIZATION})
DUNDER = re.compile(r"^__\w+__$")
ENTRY = re.compile(r"[:.]([A-Za-z_]\w*)\s*$")


def entry_points(blob: Blob) -> set[str]:
    """The names a manifest hands to the outside: the function behind each console
    script, or a package's bin names."""
    name = blob.path.rsplit("/", 1)[-1]
    text = blob.data.decode("utf-8", "replace")
    if name == "pyproject.toml":
        scripts = tomllib.loads(text).get("project", {}).get("scripts", {})
        return {m.group(1) for m in (ENTRY.search(target) for target in scripts.values()) if m}
    if name == "package.json":
        declared = json.loads(text).get("bin", {})
        return set(declared) if isinstance(declared, dict) else set()
    return set()


def exported(blob: Blob) -> set[str]:
    """The names a Python module lists in __all__."""
    found = re.search(r"__all__\s*=\s*[\[(]([^\])]*)[\])]", blob.data.decode("utf-8", "replace"))
    return set(re.findall(r"[\"']([A-Za-z_]\w*)[\"']", found.group(1))) if found else set()


def names(blob: Blob) -> Counter[str]:
    """Every identifier in a blob, however it is used."""
    return Counter(
        node.text.decode("utf-8", "replace")
        for node in lang.walk(blob.tree.root_node)
        if node.type.endswith("identifier") and node.child_count == 0
    )


def run(cfg, blobs: list[Blob]) -> Result:
    code = [b for b in blobs if b.kind in KINDS and b.tree is not None]
    ranges, findings = granted(cfg, code, "dead")
    roots: set[str] = {"main", *cfg.dead_roots}
    for blob in blobs:
        if blob.path.rsplit("/", 1)[-1] in MANIFESTS:
            roots |= entry_points(blob)
    mentions: Counter[str] = Counter()
    for blob in code:
        mentions.update(names(blob))
        roots |= exported(blob)

    bound: Counter[str] = Counter()
    sites: list[tuple[Blob, lang.Binding]] = []
    for blob in code:
        for binding in lang.bindings(blob.tree):
            bound[binding.name] += 1
            sites.append((blob, binding))

    for blob, binding in sites:
        name = binding.name
        if name in roots or DUNDER.match(name):
            continue
        if mentions[name] - bound[name] > 0:
            continue
        allowed = ranges.get(blob.path, [])
        if any(first <= binding.line <= last for first, last in allowed):
            continue
        what = f"{binding.kind} {name} is defined and nothing in the code reaches it"
        findings.append(Finding(where=f"{blob.path}:{binding.line}", what=what, kind="dead"))

    return judged(
        "dead",
        PURPOSE,
        findings,
        f"{len(findings)} definition(s) nothing reaches",
        "everything defined is reached",
        "delete it, or name it under dead.roots if something outside the code reaches it, "
        "or allow it at the site with the reason",
    )
