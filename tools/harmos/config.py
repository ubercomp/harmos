"""Project policy, on one screen, in harmos.toml.

Defaults are the bundle's rules. A project overrides them in a commit that says why,
which is the amendment procedure from rules/05-constitution.md.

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

DEFAULT_EXCLUDE = [
    ".git",
    ".mypy_cache",
    ".next",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "out",
    "target",
    "vendor",
    "*.lock",
    "*.min.js",
    "*.snap",
    "pnpm-lock.yaml",
    "uv.lock",
]

DEFAULT_DOCS = ["*.md", "*.rst", "*.txt", "docs", "LICENSE", "AGENTS.md"]

MANIFESTS = ("pyproject.toml", "package.json", "Cargo.toml")
SOURCES = "docs/sources.toml"
EXTERNAL = ("format", "lint", "test")
ORDERS = ("dependencies-first", "dependents-first", "any")
DEPENDENCIES_FIRST, DEPENDENTS_FIRST, ANY = ORDERS

MACHINE = r"(claude|chatgpt|copilot|cursor|codex|gemini|an? (ai|llm|assistant|model))"
DEFAULT_FORBIDDEN = [
    r"^co-authored-by:.*(claude|anthropic|openai|chatgpt|gpt|copilot|cursor|codex|gemini|\[bot\]|noreply@)",
    r"\bgenerated (with|by)\b",
    rf"\b(written|authored|created|made|built) (with|by) {MACHINE}\b",
    rf"\bwith the help of {MACHINE}\b",
    r"\b(claude\.ai|chatgpt\.com|chat\.openai\.com)/",
    r"\b(in|from|during|per) (this|the|our|an earlier|the previous) "
    r"(session|conversation|chat|transcript)\b",
    r"\bas (we )?discussed\b",
    r"[\U0001F916\u2728]",
]

DEFAULT_TESTS = [
    "test",
    "tests",
    "**/*_test.*",
    "**/*.test.*",
    "**/*_spec.*",
    "**/*.spec.*",
    "**/test_*.py",
    "**/conftest.py",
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
class Config:
    root: Path
    lines: int = 20_000
    optimization_lines: int = 2_000
    caps: list[tuple[str, int]] = field(default_factory=list)
    max_comment_ratio: float = 0.08
    max_spurious: int = 0
    clone_min_nodes: int = 40
    clone_max_groups: int = 0
    clone_similarity: float = 0.85
    clone_min_similar_lines: int = 12
    clone_min_prose_lines: int = 3
    clone_exempt: list[str] = field(default_factory=lambda: list(MANIFESTS))
    include: list[str] = field(default_factory=lambda: ["."])
    exclude: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE))
    tests: list[str] = field(default_factory=lambda: list(DEFAULT_TESTS))
    docs: list[str] = field(default_factory=lambda: list(DEFAULT_DOCS))
    generated: list[str] = field(default_factory=list)
    optimization: list[str] = field(default_factory=list)
    data: list[str] = field(default_factory=list)
    generate: list[dict] = field(default_factory=list)
    must_resolve: list[str] = field(default_factory=list)
    guide: str = "GUIDE.md"
    guide_order: str = DEPENDENCIES_FIRST
    dead_roots: list[str] = field(default_factory=list)
    survey_layers: list[str] = field(default_factory=list)
    guide_exempt: list[str] = field(default_factory=list)
    amendments: list[str] = field(default_factory=list)
    allow: list[dict] = field(default_factory=list)
    stealth: Path | None = None
    max_subject: int = 72
    forbidden: list[str] = field(default_factory=lambda: list(DEFAULT_FORBIDDEN))
    deadline: int = 600
    commands: dict[str, list[Command]] = field(
        default_factory=lambda: {step: [] for step in EXTERNAL}
    )


def allowances(cfg, check: str) -> list[tuple[str, int, int, str]]:
    """Policy allowances for one check as (path, first line, last line, reason); a
    missing `lines` covers the whole file, and a missing reason is the empty string."""
    out = []
    for entry in cfg.allow:
        if entry["check"] != check:
            continue
        first, _, last = str(entry.get("lines", "1-")).partition("-")
        out.append((entry["path"], int(first or 1), int(last or 10**9), entry.get("because", "")))
    return out


def granted(
    cfg, blobs: list[Blob], check: str
) -> tuple[dict[str, list[tuple[int, int]]], list[Finding]]:
    """The lines of each blob that one check must leave alone, from the policy's
    `[[allow]]` entries and from the allowances written at the site, and a finding for
    every allowance that gives no reason."""
    ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    unreasoned: list[Finding] = []
    for path, first, last, reason in allowances(cfg, check):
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


def template(name: str) -> bytes:
    """A file a new project copies, shipped inside the package: the policy with every
    threshold at its default, and the two hooks."""
    return (files("harmos") / "templates" / name).read_bytes()


def hook_dir(root: Path) -> str | None:
    """The tracked hook directory, if core.hooksPath names one inside the repository."""
    found = git_search(root, "config", "core.hooksPath")
    if found is None:
        return None
    path = found.strip().rstrip("/")
    return None if path.startswith(("/", ".git/")) else path


def governed(cfg) -> list[str]:
    """The policy file and the hook directory. The constitution governs them, not the
    policy, so they come from the file name and from git rather than from a setting
    that could remove them: the amendments step lists them and the guide exempts them."""
    patterns = [f"/{FILENAME}"]
    hooks = hook_dir(cfg.root)
    if hooks:
        patterns.append(f"/{hooks}/*")
    return patterns


def load(root: Path) -> Config:
    cfg = Config(root=root)
    path = root / FILENAME
    if not path.is_file():
        hidden = git_dir(root) / STEALTH
        path = hidden / FILENAME
        if not path.is_file():
            return cfg
        cfg.stealth = hidden
        cfg.guide = os.path.relpath(hidden / "GUIDE.md", root)

    raw = tomllib.loads(path.read_text())
    budget = raw.get("budget", {})
    cfg.lines = int(budget.get("lines", cfg.lines))
    cfg.optimization_lines = int(budget.get("optimization_lines", cfg.optimization_lines))
    cfg.caps = [(pattern, int(limit)) for pattern, limit in raw.get("caps", {}).items()]

    comments = raw.get("comments", {})
    cfg.max_comment_ratio = float(comments.get("max_ratio", cfg.max_comment_ratio))
    cfg.max_spurious = int(comments.get("max_spurious", cfg.max_spurious))

    clones = raw.get("clones", {})
    cfg.clone_min_nodes = int(clones.get("min_nodes", cfg.clone_min_nodes))
    cfg.clone_max_groups = int(clones.get("max_groups", cfg.clone_max_groups))
    cfg.clone_similarity = float(clones.get("similarity", cfg.clone_similarity))
    cfg.clone_min_similar_lines = int(clones.get("min_similar_lines", cfg.clone_min_similar_lines))
    cfg.clone_min_prose_lines = int(clones.get("min_prose_lines", cfg.clone_min_prose_lines))
    cfg.clone_exempt = [*MANIFESTS, *clones.get("exempt", [])]

    paths = raw.get("paths", {})
    cfg.include = list(paths.get("include", cfg.include))
    cfg.exclude = [*DEFAULT_EXCLUDE, *paths.get("exclude", [])]
    cfg.tests = list(paths.get("tests", cfg.tests))
    cfg.docs = list(paths.get("docs", cfg.docs))
    cfg.generated = list(paths.get("generated", []))
    cfg.optimization = list(paths.get("optimization", []))
    cfg.data = list(paths.get("data", []))

    cfg.generate = list(raw.get("generate", []))
    cfg.must_resolve = list(raw.get("links", {}).get("must_resolve", []))

    guide = raw.get("guide", {})
    cfg.guide = str(guide.get("file", cfg.guide))
    cfg.guide_order = str(guide.get("order", cfg.guide_order))
    if cfg.guide_order not in ORDERS:
        raise ValueError(f"guide.order must be one of {', '.join(ORDERS)}, not {cfg.guide_order!r}")
    cfg.allow = list(raw.get("allow", []))
    cfg.dead_roots = list(raw.get("dead", {}).get("roots", []))
    cfg.survey_layers = list(raw.get("survey", {}).get("layers", []))
    cfg.guide_exempt = list(guide.get("exempt", []))
    cfg.amendments = list(raw.get("amendments", {}).get("paths", cfg.amendments))

    note = raw.get("message", {})
    cfg.max_subject = int(note.get("max_subject", cfg.max_subject))
    cfg.forbidden = [*DEFAULT_FORBIDDEN, *note.get("forbidden", [])]

    commands = raw.get("commands", {})
    cfg.deadline = int(commands.get("deadline", cfg.deadline))
    cfg.commands = {
        step: [command(c, cfg.deadline) for c in commands.get(step, [])] for step in EXTERNAL
    }
    return cfg
