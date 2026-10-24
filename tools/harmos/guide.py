"""The reading order, and the four things about it a machine can actually settle.

Whether the guide's prose is *true* is not checkable. These are:

- resolution: every path it names exists, which `links` covers generally
- coverage: every counted file is either in the reading order or declared exempt;
  a file is read where a sentence opens with it, not where it is named in passing
- order: the declared direction holds against what each file imports, dependencies first
  by default, or the descent from the entry point, or none, since a module's opening
  statement defines it before its code is read
- co-change: adding or removing a file obliges the same commit to touch the guide

The third is the interesting one. It is Steele's constraint, that a thing is defined
in terms of what the reader already has, applied to a dependency graph.
"""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict

from . import lang
from .blobs import Blob, Kind, directory, git, matches
from .config import ANY, DEPENDENCIES_FIRST, DEPENDENTS_FIRST, governed
from .result import Finding, Result, passing

PURPOSE = (
    "a system with no stated reading order is understood by whoever has already read "
    "it, which is a dependence rather than a document"
)

KINDS = frozenset({Kind.CODE, Kind.OPTIMIZATION})

SUFFIXES = (
    "",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".rs",
    ".go",
    "/index.ts",
    "/__init__.py",
    "/mod.rs",
)

IMPORT_TYPES = frozenset(
    {
        "import_statement",
        "import_from_statement",
        "import_declaration",
        "use_declaration",
        "mod_item",
    }
)

RELATIVE_PY = re.compile(r"^\s*from\s+(\.+)([A-Za-z0-9_.]*)\s+import\s+(.*)$", re.DOTALL)
RELATIVE_JS = re.compile(r"""['"](\.{1,2}/[^'"]*)['"]""")
RUST_PATH = re.compile(r"\b(crate|super)((?:::[A-Za-z_]\w*)*)(?:::\{([^}]*)\})?")
RUST_MOD = re.compile(r"\bmod\s+([A-Za-z_]\w*)\s*;")
CRATE_ROOTS = ("lib", "main")


def _normalize(parts: list[str]) -> str:
    out: list[str] = []
    for part in parts:
        if part in {"", "."}:
            continue
        if part == "..":
            if out:
                out.pop()
            continue
        out.append(part)
    return "/".join(out)


def _python(text: str, directory: str) -> set[str]:
    found = RELATIVE_PY.match(text)
    if not found:
        return set()
    dots, module, names = found.groups()
    base = directory.split("/") if directory else []
    for _ in range(len(dots) - 1):
        if base:
            base.pop()
    if module:
        return {_normalize([*base, *module.split(".")])}
    items = re.sub(r"[()]", " ", names).split(",")
    return {_normalize([*base, item.split()[0]]) for item in items if item.strip()}


def _javascript(text: str, directory: str) -> set[str]:
    return {
        _normalize([*directory.split("/"), *target.split("/")])
        for target in RELATIVE_JS.findall(text)
    }


def _rust_module(path: str) -> str:
    """The directory a Rust file's child modules live in: its own directory for a crate
    root or a mod.rs, otherwise a directory named after the file."""
    directory, _, name = path.rpartition("/")
    stem = name[: -len(".rs")]
    return directory if stem in {"mod", *CRATE_ROOTS} else f"{directory}/{stem}"


def _rust_src(path: str) -> str:
    parts = path.split("/")
    if "src" not in parts:
        return directory(path)
    last = len(parts) - 1 - parts[::-1].index("src")
    return "/".join(parts[: last + 1])


def _rust(text: str, path: str, whole: str) -> set[str]:
    """Stems a Rust file is read after: a module it declares and names, and every prefix
    of a crate:: or super:: path, since the item may be defined at any of them."""
    out: set[str] = set()
    module = _rust_module(path)
    src = _rust_src(path)
    for name in RUST_MOD.findall(text):
        if re.search(rf"\b{name}::", whole):
            out.add(f"{module}/{name}")
    for anchor, segments, items in RUST_PATH.findall(text):
        if anchor == "crate":
            base = src
        else:
            base = directory(module)
            out.update({base} if base != src else {f"{src}/{root}" for root in CRATE_ROOTS})
        head = [s for s in segments.split("::") if s]
        tails = [i.strip().split("::")[0].split(" as ")[0].strip() for i in items.split(",")]
        for tail in tails if items else [""]:
            parts = [*head, *([tail] if tail and tail not in {"self", "*"} else [])]
            for k in range(1, len(parts) + 1):
                out.add("/".join([base, *parts[:k]]) if base else "/".join(parts[:k]))
    return out


def import_targets(blob: Blob) -> set[str]:
    """Repo-relative stems this file imports from inside the repository, for Python,
    TypeScript and Rust, the toolchains rule 80 names, and only relative imports,
    which are the ones a reading order depends on."""
    if blob.tree is None or blob.language is None:
        return set()
    here = directory(blob.path)
    whole = blob.data.decode("utf-8", "replace")

    out: set[str] = set()
    for node in lang.walk(blob.tree.root_node):
        if node.type not in IMPORT_TYPES:
            continue
        text = (
            whole[node.start_byte : node.end_byte]
            if whole.isascii()
            else blob.data[node.start_byte : node.end_byte].decode("utf-8", "replace")
        )
        if blob.language == "python":
            out |= _python(text, here)
        elif blob.language in {"typescript", "tsx", "javascript"}:
            out |= _javascript(text, here)
        elif blob.language == "rust":
            out |= _rust(text, blob.path, whole)
    return {stem for stem in out if stem}


def crate_edges(blobs: list[Blob]) -> dict[str, set[str]]:
    """From each crate's root file to the root of every crate it depends on by path,
    read from the manifests, with a path inherited from the workspace resolved too."""
    present = {b.path for b in blobs}
    manifests = [
        (
            directory(b.path),
            tomllib.loads(b.data.decode("utf-8", "replace")),
        )
        for b in blobs
        if b.path.rsplit("/", 1)[-1] == "Cargo.toml"
    ]

    def root(crate: str) -> str | None:
        names = (_normalize([*crate.split("/"), "src", f"{n}.rs"]) for n in CRATE_ROOTS)
        return next((name for name in names if name in present), None)

    shared = {
        name: _normalize([*crate.split("/"), *spec["path"].split("/")])
        for crate, raw in manifests
        for name, spec in raw.get("workspace", {}).get("dependencies", {}).items()
        if isinstance(spec, dict) and "path" in spec
    }
    out: dict[str, set[str]] = defaultdict(set)
    for crate, raw in manifests:
        source = root(crate)
        if source is None:
            continue
        for table in ("dependencies", "dev-dependencies", "build-dependencies"):
            for name, spec in raw.get(table, {}).items():
                if not isinstance(spec, dict):
                    continue
                if "path" in spec:
                    wanted = _normalize([*crate.split("/"), *spec["path"].split("/")])
                elif spec.get("workspace"):
                    wanted = shared.get(name)
                else:
                    continue
                target = root(wanted) if wanted is not None else None
                if target and target != source:
                    out[source].add(target)
    return dict(out)


def read_after(blob: Blob, present: set[str], crates: dict[str, set[str]]) -> set[str]:
    """The files this one is read after: what it imports from inside the repository,
    and the root of each crate its own crate depends on."""
    targets = {resolve(stem, present) for stem in import_targets(blob)}
    targets |= crates.get(blob.path, set())
    return {t for t in targets if t and t != blob.path}


OPENS = re.compile(r"(?:\A|[.:;]\s+|\n[ \t]*(?:[-*+]|\d+[.)])?[ \t]*)`?\Z")


def positions(text: str, paths: list[str]) -> dict[str, int]:
    """Where each path is read: the first sentence or list item that opens with it. A
    path no sentence opens with is read where it is first named, so coverage holds
    either way, but naming a file in passing is not reading it."""
    found = {}
    for path in paths:
        first = text.find(path)
        if first < 0:
            continue
        found[path] = first
        at = first
        while at >= 0:
            if OPENS.search(text[max(0, at - 40) : at]):
                found[path] = at
                break
            at = text.find(path, at + 1)
    return found


def counted(cfg, blobs: list[Blob]) -> list[Blob]:
    """Every code blob the guide must name. The policy file and the hook directory are
    exempt by construction, since the amendments step lists them instead."""
    exempt = [*governed(cfg), *cfg.guide_exempt]
    return [blob for blob in blobs if blob.kind in KINDS and not matches(blob.path, exempt)]


def resolve(stem: str, present: set[str]) -> str | None:
    for suffix in SUFFIXES:
        candidate = f"{stem}{suffix}"
        if candidate in present:
            return candidate
    return None


def name_status(listing: str) -> list[tuple[str, str]]:
    """(status, path) pairs from `git diff --name-status -z`; a rename reports its
    new name."""
    fields = [part for part in listing.split("\0") if part]
    out = []
    index = 0
    while index < len(fields) - 1:
        status = fields[index]
        if status.startswith("R"):
            out.append((status, fields[index + 2]))
            index += 3
            continue
        out.append((status, fields[index + 1]))
        index += 2
    return out


def run(cfg, blobs: list[Blob], staged: bool = False) -> Result:
    by_path = {blob.path: blob for blob in blobs}
    guide = by_path.get(cfg.guide)
    inside = counted(cfg, blobs)
    if guide is None and not inside:
        return passing("guide", PURPOSE, "no counted file, so no reading order is due")
    if guide is None:
        return Result(
            name="guide",
            purpose=PURPOSE,
            ok=False,
            headline=f"{cfg.guide} is missing",
            findings=[
                Finding(
                    where=cfg.guide,
                    what="no reading order for this system",
                    kind="missing",
                )
            ],
            advice="write it: what to read first, in what order, and what each part guarantees",
        )

    text = guide.data.decode("utf-8", "replace")
    present = set(by_path)
    position = positions(text, [blob.path for blob in inside])
    crates = crate_edges(blobs)
    findings: list[Finding] = []

    for blob in inside:
        if blob.path not in position:
            findings.append(
                Finding(
                    where=blob.path,
                    what="not in the reading order",
                    kind="uncovered",
                )
            )

    for blob in inside:
        here = position.get(blob.path)
        if here is None or cfg.guide_order == ANY:
            continue
        for target in read_after(blob, present, crates):
            there = position.get(target)
            if there is None:
                continue
            if cfg.guide_order == DEPENDENCIES_FIRST and there > here:
                what = f"is read before {target}, which it depends on"
            elif cfg.guide_order == DEPENDENTS_FIRST and there < here:
                what = f"is read after {target}, which it depends on, and the order descends"
            else:
                continue
            findings.append(Finding(where=blob.path, what=what, kind="out-of-order"))

    if staged and cfg.stealth is None:
        entries = name_status(git(cfg.root, "diff", "--cached", "--name-status", "-z"))
        touched = {path for _status, path in entries}
        structural = [
            path
            for status, path in entries
            if status[0] in {"A", "D", "R"} and (path in present or not path.startswith("docs/"))
        ]
        if structural and cfg.guide not in touched:
            findings.append(
                Finding(
                    where=cfg.guide,
                    what=f"{len(structural)} file(s) added or removed without touching the guide",
                    detail="\n".join(structural[:8]),
                    kind="stale",
                )
            )

    kinds = {finding.kind for finding in findings}
    return Result(
        name="guide",
        purpose=PURPOSE,
        ok=not findings,
        headline=(
            f"{len(position)} file(s) in order, all covered"
            if not findings
            else ", ".join(sorted(kinds))
        ),
        findings=findings,
        table=[("covered", f"{len(position)} / {len(inside)}")],
        advice=(
            "add the file to the reading order, move it to where the declared direction "
            "puts it, or list it under guide.exempt with a reason in the commit message"
        ),
    )
