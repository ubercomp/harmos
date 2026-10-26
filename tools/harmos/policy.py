"""Project policy, on one screen, in harmos.toml.

Defaults are the template shipped in the package, parsed once, so there is one copy of
them. A project overrides them in a commit that says why, which is the amendment
procedure from rules/05-constitution.md, and a list it sets replaces the template's
rather than extending it, so every path outside the count is visible in the policy.

A tree that must not carry the policy keeps it in stealth: under the git directory, in
a `harmos` folder beside the hooks, found when the root has no policy file. The guide
and the design live there too, and allowances are `[[allow]]` entries in the policy
rather than comments in the tree.
"""

from __future__ import annotations

import os
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

from . import lang
from .blobs import Blob, git_dir, git_search
from .result import Finding

FILENAME = "harmos.toml"
STEALTH = "harmos"


def template(name: str) -> bytes:
    """A file a new project copies, shipped inside the package: the policy with every
    threshold and path list at its default, and the two hooks."""
    return (files("harmos") / "templates" / name).read_bytes()


TEMPLATE = tomllib.loads(template(FILENAME).decode())
PATHS = TEMPLATE["paths"]

MANIFESTS = ("pyproject.toml", "package.json", "Cargo.toml")
SOURCES = "docs/sources.toml"
EXTERNAL = ("format", "lint", "test")
ORDERS = ("dependencies-first", "dependents-first", "any")
DEPENDENCIES_FIRST, DEPENDENTS_FIRST, ANY = ORDERS

MACHINE = (
    r"(claude|anthropic|chatgpt|openai|gpt-?\d|copilot|cursor|codex|gemini|"
    r"an? (ai|llm|assistant|model|agent))"
)
CREDIT = (
    r"(written|authored|created|made|built|drafted|reviewed|assisted|suggested|paired|"
    r"co-written|co-authored)"
)
DEFAULT_FORBIDDEN = [
    rf"^[a-z][a-z-]*-by:.*({MACHINE}|\[bot\]|noreply@)",
    r"\bgenerated (with|by)\b",
    rf"\b{CREDIT} (with|by) {MACHINE}\b",
    rf"\bwith (the )?help (of|from) {MACHINE}\b",
    rf"\b{MACHINE} (wrote|generated|drafted|suggested|reviewed|helped|produced)\b",
    r"\b(ai|llm)-(generated|assisted|written|drafted)\b",
    r"\b(claude\.ai|chatgpt\.com|chat\.openai\.com)/",
    r"\b(in|from|during|per) (this|the|our|an earlier|the previous) "
    r"(session|conversation|chat|transcript)\b",
    r"\bas (we )?discussed\b",
    r"[\U0001F916\u2728]",
]


@dataclass(frozen=True)
class Command:
    """A declared formatter, linter or test runner: `run` is the shell line, `when` the
    path patterns at least one measured file must match for it to run, empty meaning
    always, and `deadline` the seconds it may take."""

    run: str
    when: tuple[str, ...] = ()
    deadline: int = 600


def command(raw, deadline: int) -> Command:
    if isinstance(raw, str):
        return Command(raw, (), deadline)
    return Command(raw["run"], tuple(raw.get("when", [])), int(raw.get("deadline", deadline)))


@dataclass
class Policy:
    root: Path
    lines: int = TEMPLATE["budget"]["lines"]
    optimization_lines: int = TEMPLATE["budget"]["optimization_lines"]
    caps: list[tuple[str, int]] = field(default_factory=list)
    max_comment_ratio: float = TEMPLATE["comments"]["max_ratio"]
    max_spurious: int = TEMPLATE["comments"]["max_spurious"]
    clone_min_nodes: int = TEMPLATE["clones"]["min_nodes"]
    clone_max_groups: int = TEMPLATE["clones"]["max_groups"]
    clone_similarity: float = TEMPLATE["clones"]["similarity"]
    clone_min_similar_lines: int = TEMPLATE["clones"]["min_similar_lines"]
    clone_min_prose_lines: int = TEMPLATE["clones"]["min_prose_lines"]
    clone_exempt: list[str] = field(
        default_factory=lambda: [*MANIFESTS, *TEMPLATE["clones"]["exempt"]]
    )
    include: list[str] = field(default_factory=lambda: list(PATHS["include"]))
    exclude: list[str] = field(default_factory=lambda: list(PATHS["exclude"]))
    tests: list[str] = field(default_factory=lambda: list(PATHS["tests"]))
    docs: list[str] = field(default_factory=lambda: list(PATHS["docs"]))
    generated: list[str] = field(default_factory=lambda: list(PATHS["generated"]))
    optimization: list[str] = field(default_factory=lambda: list(PATHS["optimization"]))
    data: list[str] = field(default_factory=lambda: list(PATHS["data"]))
    generate: list[dict] = field(default_factory=list)
    must_resolve: list[str] = field(default_factory=list)
    guide: str = TEMPLATE["guide"]["file"]
    guide_order: str = TEMPLATE["guide"]["order"]
    dead_roots: list[str] = field(default_factory=lambda: list(TEMPLATE["dead"]["roots"]))
    survey_layers: list[str] = field(default_factory=lambda: list(TEMPLATE["survey"]["layers"]))
    guide_exempt: list[str] = field(default_factory=lambda: list(TEMPLATE["guide"]["exempt"]))
    amendments: list[str] = field(default_factory=lambda: list(TEMPLATE["amendments"]["paths"]))
    allow: list[dict] = field(default_factory=list)
    stealth: Path | None = None
    max_subject: int = TEMPLATE["message"]["max_subject"]
    forbidden: list[str] = field(default_factory=lambda: list(DEFAULT_FORBIDDEN))
    deadline: int = TEMPLATE["commands"]["deadline"]
    commands: dict[str, list[Command]] = field(
        default_factory=lambda: {step: [] for step in EXTERNAL}
    )


def allowances(policy, check: str) -> list[tuple[str, int, int, str]]:
    """Policy allowances for one check as (path, first line, last line, reason); a
    missing `lines` covers the whole file, and a missing reason is the empty string."""
    out = []
    for entry in policy.allow:
        if entry["check"] != check:
            continue
        first, _, last = str(entry.get("lines", "1-")).partition("-")
        out.append((entry["path"], int(first or 1), int(last or 10**9), entry.get("because", "")))
    return out


def granted(
    policy, blobs: list[Blob], check: str
) -> tuple[dict[str, list[tuple[int, int]]], list[Finding]]:
    """The lines of each blob that one check must leave alone, from the policy's
    `[[allow]]` entries and from the allowances written at the site, and a finding for
    every allowance that gives no reason."""
    ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    unreasoned: list[Finding] = []
    for path, first, last, reason in allowances(policy, check):
        if reason:
            ranges[path].append((first, last))
        else:
            unreasoned.append(
                Finding(f"{path}:{first}", f"allow {check} without a reason", kind="allowance")
            )
    for blob in blobs:
        for grant in lang.allowances(blob.tree, blob.data):
            if grant.check != check:
                continue
            if grant.reason:
                ranges[blob.path].append((grant.first_line, grant.last_line))
            else:
                where = f"{blob.path}:{grant.first_line}"
                unreasoned.append(
                    Finding(where, f"allow {check} without a reason", kind="allowance")
                )
    return ranges, unreasoned


def hook_dir(root: Path) -> str | None:
    """The tracked hook directory, if core.hooksPath names one inside the repository."""
    found = git_search(root, "config", "core.hooksPath")
    if found is None:
        return None
    path = found.strip().rstrip("/")
    return None if path.startswith(("/", ".git/")) else path


def governed(policy) -> list[str]:
    """The policy file and the hook directory. The constitution governs them, not the
    policy, so they come from the file name and from git rather than from a setting
    that could remove them: the amendments step lists them and the guide exempts them."""
    patterns = [f"/{FILENAME}"]
    hooks = hook_dir(policy.root)
    if hooks:
        patterns.append(f"/{hooks}/*")
    return patterns


def load(root: Path) -> Policy:
    policy = Policy(root=root)
    path = root / FILENAME
    if not path.is_file():
        hidden = git_dir(root) / STEALTH
        path = hidden / FILENAME
        if not path.is_file():
            return policy
        policy.stealth = hidden

    raw = tomllib.loads(path.read_text())
    budget = raw.get("budget", {})
    policy.lines = int(budget.get("lines", policy.lines))
    policy.optimization_lines = int(budget.get("optimization_lines", policy.optimization_lines))
    policy.caps = [(pattern, int(limit)) for pattern, limit in raw.get("caps", {}).items()]

    comments = raw.get("comments", {})
    policy.max_comment_ratio = float(comments.get("max_ratio", policy.max_comment_ratio))
    policy.max_spurious = int(comments.get("max_spurious", policy.max_spurious))

    clones = raw.get("clones", {})
    policy.clone_min_nodes = int(clones.get("min_nodes", policy.clone_min_nodes))
    policy.clone_max_groups = int(clones.get("max_groups", policy.clone_max_groups))
    policy.clone_similarity = float(clones.get("similarity", policy.clone_similarity))
    policy.clone_min_similar_lines = int(
        clones.get("min_similar_lines", policy.clone_min_similar_lines)
    )
    policy.clone_min_prose_lines = int(clones.get("min_prose_lines", policy.clone_min_prose_lines))
    policy.clone_exempt = [*MANIFESTS, *clones.get("exempt", [])]

    paths = raw.get("paths", {})
    policy.include = list(paths.get("include", policy.include))
    policy.exclude = list(paths.get("exclude", policy.exclude))
    policy.tests = list(paths.get("tests", policy.tests))
    policy.docs = list(paths.get("docs", policy.docs))
    policy.generated = list(paths.get("generated", policy.generated))
    policy.optimization = list(paths.get("optimization", policy.optimization))
    policy.data = list(paths.get("data", policy.data))

    policy.generate = list(raw.get("generate", []))
    policy.must_resolve = list(raw.get("links", {}).get("must_resolve", []))

    guide = raw.get("guide", {})
    name = str(guide.get("file", policy.guide))
    policy.guide = os.path.relpath(policy.stealth / name, root) if policy.stealth else name
    policy.guide_order = str(guide.get("order", policy.guide_order))
    if policy.guide_order not in ORDERS:
        raise ValueError(
            f"guide.order must be one of {', '.join(ORDERS)}, not {policy.guide_order!r}"
        )
    policy.allow = list(raw.get("allow", []))
    policy.dead_roots = list(raw.get("dead", {}).get("roots", policy.dead_roots))
    policy.survey_layers = list(raw.get("survey", {}).get("layers", policy.survey_layers))
    policy.guide_exempt = list(guide.get("exempt", policy.guide_exempt))
    policy.amendments = list(raw.get("amendments", {}).get("paths", policy.amendments))

    note = raw.get("message", {})
    policy.max_subject = int(note.get("max_subject", policy.max_subject))
    policy.forbidden = [*DEFAULT_FORBIDDEN, *note.get("forbidden", [])]

    commands = raw.get("commands", {})
    policy.deadline = int(commands.get("deadline", policy.deadline))
    policy.commands = {
        step: [command(c, policy.deadline) for c in commands.get(step, [])] for step in EXTERNAL
    }
    return policy
