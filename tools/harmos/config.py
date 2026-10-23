"""Project policy, on one screen, in harmos.toml.

Defaults are the bundle's rules. A project overrides them in a commit that says why,
which is the amendment procedure from rules/05-constitution.md.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

FILENAME = "harmos.toml"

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


@dataclass
class Config:
    root: Path
    lines: int = 20_000
    optimization_lines: int = 2_000
    max_comment_ratio: float = 0.08
    max_spurious: int = 0
    clone_min_nodes: int = 40
    clone_max_groups: int = 0
    clone_similarity: float = 0.85
    clone_min_similar_lines: int = 12
    clone_min_prose_lines: int = 3
    include: list[str] = field(default_factory=lambda: ["."])
    exclude: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE))
    tests: list[str] = field(default_factory=lambda: list(DEFAULT_TESTS))
    docs: list[str] = field(default_factory=lambda: list(DEFAULT_DOCS))
    generated: list[str] = field(default_factory=list)
    optimization: list[str] = field(default_factory=list)
    allow_clones: list[str] = field(default_factory=list)
    allow_comments: list[str] = field(default_factory=list)
    generate: list[dict] = field(default_factory=list)
    must_resolve: list[str] = field(default_factory=list)
    guide: str = "GUIDE.md"
    guide_exempt: list[str] = field(default_factory=list)
    amendments: list[str] = field(default_factory=lambda: ["harmos.toml", ".git-hooks/*"])
    format: list[str] = field(default_factory=list)
    lint: list[str] = field(default_factory=list)
    test: list[str] = field(default_factory=list)


def load(root: Path) -> Config:
    cfg = Config(root=root)
    path = root / FILENAME
    if not path.is_file():
        return cfg

    raw = tomllib.loads(path.read_text())
    budget = raw.get("budget", {})
    cfg.lines = int(budget.get("lines", cfg.lines))
    cfg.optimization_lines = int(budget.get("optimization_lines", cfg.optimization_lines))

    comments = raw.get("comments", {})
    cfg.max_comment_ratio = float(comments.get("max_ratio", cfg.max_comment_ratio))
    cfg.max_spurious = int(comments.get("max_spurious", cfg.max_spurious))
    cfg.allow_comments = list(comments.get("allow", []))

    clones = raw.get("clones", {})
    cfg.clone_min_nodes = int(clones.get("min_nodes", cfg.clone_min_nodes))
    cfg.clone_max_groups = int(clones.get("max_groups", cfg.clone_max_groups))
    cfg.clone_similarity = float(clones.get("similarity", cfg.clone_similarity))
    cfg.clone_min_similar_lines = int(clones.get("min_similar_lines", cfg.clone_min_similar_lines))
    cfg.clone_min_prose_lines = int(clones.get("min_prose_lines", cfg.clone_min_prose_lines))
    cfg.allow_clones = list(clones.get("allow", []))

    paths = raw.get("paths", {})
    cfg.include = list(paths.get("include", cfg.include))
    cfg.exclude = [*DEFAULT_EXCLUDE, *paths.get("exclude", [])]
    cfg.tests = list(paths.get("tests", cfg.tests))
    cfg.docs = list(paths.get("docs", cfg.docs))
    cfg.generated = list(paths.get("generated", []))
    cfg.optimization = list(paths.get("optimization", []))

    cfg.generate = list(raw.get("generate", []))
    cfg.must_resolve = list(raw.get("links", {}).get("must_resolve", []))

    guide = raw.get("guide", {})
    cfg.guide = str(guide.get("file", cfg.guide))
    cfg.guide_exempt = list(guide.get("exempt", []))
    cfg.amendments = list(raw.get("amendments", {}).get("paths", cfg.amendments))

    commands = raw.get("commands", {})
    cfg.format = list(commands.get("format", []))
    cfg.lint = list(commands.get("lint", []))
    cfg.test = list(commands.get("test", []))
    return cfg
