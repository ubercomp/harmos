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


SETTINGS = (
    ("lines", "budget", "lines", int),
    ("optimization_lines", "budget", "optimization_lines", int),
    ("max_comment_ratio", "comments", "max_ratio", float),
    ("max_spurious", "comments", "max_spurious", int),
    ("clone_min_nodes", "clones", "min_nodes", int),
    ("clone_max_groups", "clones", "max_groups", int),
    ("clone_similarity", "clones", "similarity", float),
    ("clone_min_similar_lines", "clones", "min_similar_lines", int),
    ("clone_min_prose_lines", "clones", "min_prose_lines", int),
    ("include", "paths", "include", list),
    ("exclude", "paths", "exclude", list),
    ("tests", "paths", "tests", list),
    ("docs", "paths", "docs", list),
    ("generated", "paths", "generated", list),
    ("optimization", "paths", "optimization", list),
    ("data", "paths", "data", list),
    ("must_resolve", "links", "must_resolve", list),
    ("guide", "guide", "file", str),
    ("guide_order", "guide", "order", str),
    ("guide_exempt", "guide", "exempt", list),
    ("dead_roots", "dead", "roots", list),
    ("survey_layers", "survey", "layers", list),
    ("amendments", "amendments", "paths", list),
    ("max_subject", "message", "max_subject", int),
    ("disclosure", "message", "disclosure", list),
    ("deadline", "commands", "deadline", int),
)


@dataclass
class Policy:
    """The project's policy: every value is the template's at construction, and `load`
    lays the project's file over it."""

    root: Path
    lines: int = 0
    optimization_lines: int = 0
    caps: list[tuple[str, int]] = field(default_factory=list)
    max_comment_ratio: float = 0.0
    max_spurious: int = 0
    clone_min_nodes: int = 0
    clone_max_groups: int = 0
    clone_similarity: float = 0.0
    clone_min_similar_lines: int = 0
    clone_min_prose_lines: int = 0
    clone_exempt: list[str] = field(default_factory=list)
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    docs: list[str] = field(default_factory=list)
    generated: list[str] = field(default_factory=list)
    optimization: list[str] = field(default_factory=list)
    data: list[str] = field(default_factory=list)
    generate: list[dict] = field(default_factory=list)
    must_resolve: list[str] = field(default_factory=list)
    guide: str = ""
    guide_order: str = ""
    dead_roots: list[str] = field(default_factory=list)
    survey_layers: list[str] = field(default_factory=list)
    guide_exempt: list[str] = field(default_factory=list)
    amendments: list[str] = field(default_factory=list)
    allow: list[dict] = field(default_factory=list)
    stealth: Path | None = None
    max_subject: int = 0
    forbidden: list[str] = field(default_factory=list)
    disclosure: list[str] = field(default_factory=list)
    deadline: int = 0
    commands: dict[str, list[Command]] = field(
        default_factory=lambda: {step: [] for step in EXTERNAL}
    )

    def __post_init__(self) -> None:
        overlay(self, TEMPLATE)


def overlay(policy: Policy, raw: dict) -> None:
    """Apply what a TOML document sets onto the policy and leave the rest as it is: the
    template at construction, then the project's file, so a list the file sets replaces
    the template's."""
    for attr, section, key, cast in SETTINGS:
        if key in raw.get(section, {}):
            setattr(policy, attr, cast(raw[section][key]))
    if "caps" in raw:
        policy.caps = [(pattern, int(limit)) for pattern, limit in raw["caps"].items()]
    if "exempt" in raw.get("clones", {}):
        policy.clone_exempt = [*MANIFESTS, *raw["clones"]["exempt"]]
    if "forbidden" in raw.get("message", {}):
        policy.forbidden = [*DEFAULT_FORBIDDEN, *raw["message"]["forbidden"]]
    for step in EXTERNAL:
        if step in raw.get("commands", {}):
            policy.commands[step] = [command(c, policy.deadline) for c in raw["commands"][step]]
    for key in ("generate", "allow"):
        if key in raw:
            setattr(policy, key, list(raw[key]))
    if policy.guide_order not in ORDERS:
        raise ValueError(
            f"guide.order must be one of {', '.join(ORDERS)}, not {policy.guide_order!r}"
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
    overlay(policy, tomllib.loads(path.read_text()))
    if policy.stealth:
        policy.guide = os.path.relpath(policy.stealth / policy.guide, root)
    return policy
