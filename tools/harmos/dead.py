"""A definition nothing reaches.

rules/30-budget.md: tests are the oracle and not the system, so a definition only a test
reaches is budget spent on nothing the system does. Reach starts from the roots, a
console script's entry, main, a dunder, a name in `__all__`, whatever the policy lists
under `dead.roots`, and every name mentioned outside any definition, and follows the
names each reached definition mentions inside its own span, so a dead definition keeps
nothing alive. An inline test is neither a reader nor a thing to be read. A C macro's
body is one opaque token to the grammar and is read for the names it uses. A definition
reached only through a name built later, by a registry, a decorator, a macro that pastes
tokens or reflection, carries an allowance, and a C prototype beside its definition is
named once. Reach is by name across the whole tree, not by
import: a name defined in two files stays alive while either is used, so the check sees
only what nothing names anywhere, and a green result says that much and no more.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections import defaultdict

from . import lang
from .blobs import Blob, Kind
from .policy import MANIFESTS, granted
from .result import Finding, Result, judged

PURPOSE = (
    "a definition only a test reaches, or nothing reaches, is budget spent on nothing "
    "the system does, and the next reader will keep it alive out of caution"
)
KINDS = frozenset({Kind.CODE, Kind.OPTIMIZATION})
DUNDER = re.compile(r"^__\w+__$")
ENTRY = re.compile(r"[:.]([A-Za-z_]\w*)\s*$")
TOKEN = re.compile(r"[A-Za-z_]\w*")
OPAQUE = frozenset({"preproc_arg"})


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


def inside(start: int, spans: list[tuple[int, int]]) -> bool:
    return any(first <= start < last for first, last in spans)


def mentions(blob: Blob, tests: list[tuple[int, int]]) -> list[tuple[str, int]]:
    """Every name a blob uses, with the byte it is used at, except inside an inline test.
    A C macro's body is one opaque token, so its names are read from its text."""
    out: list[tuple[str, int]] = []
    for node in lang.walk(blob.tree.root_node):
        if node.child_count or inside(node.start_byte, tests):
            continue
        text = node.text.decode("utf-8", "replace")
        if node.type.endswith("identifier"):
            out.append((text, node.start_byte))
        elif node.type in OPAQUE:
            out.extend((token, node.start_byte) for token in TOKEN.findall(text))
    return out


def run(policy, blobs: list[Blob]) -> Result:
    code = [b for b in blobs if b.kind in KINDS and b.tree is not None]
    ranges, findings = granted(policy, code, "dead")
    reached: set[str] = {"main", *policy.dead_roots}
    for blob in blobs:
        if blob.path.rsplit("/", 1)[-1] in MANIFESTS:
            reached |= entry_points(blob)

    uses: dict[str, set[str]] = defaultdict(set)
    sites: list[tuple[Blob, lang.Binding]] = []
    for blob in code:
        tests = lang.inline_tests(blob.tree, blob.language)
        reached |= exported(blob)
        bound = [b for b in lang.bindings(blob.tree) if not inside(b.start, tests)]
        sites.extend((blob, b) for b in bound)
        for name, at in mentions(blob, tests):
            owner = next((b.name for b in bound if b.start <= at < b.end), None)
            if owner is None:
                reached.add(name)
            else:
                uses[owner].add(name)

    frontier = list(reached)
    while frontier:
        name = frontier.pop()
        for used in uses.get(name, ()):
            if used not in reached:
                reached.add(used)
                frontier.append(used)

    named: set[tuple[str, str]] = set()
    for blob, binding in sites:
        name = binding.name
        if name in reached or DUNDER.match(name) or (blob.path, name) in named:
            continue
        named.add((blob.path, name))
        if any(first <= binding.line <= last for first, last in ranges.get(blob.path, [])):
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
