"""Extension to grammar, and the one place that knows anything language-specific.

Maps a path to a tree-sitter parser and classifies nodes as comment, doc comment or
definition. Every other check reads structure through here, so adding a language is a
single-table change.
"""

from __future__ import annotations

import re
from functools import cache

EXTENSIONS: dict[str, str] = {
    ".c": "c",
    ".cc": "cpp",
    ".clj": "clojure",
    ".cpp": "cpp",
    ".cs": "csharp",
    ".css": "css",
    ".cxx": "cpp",
    ".ex": "elixir",
    ".exs": "elixir",
    ".erl": "erlang",
    ".go": "go",
    ".h": "c",
    ".hcl": "hcl",
    ".hpp": "cpp",
    ".hrl": "erlang",
    ".hs": "haskell",
    ".html": "html",
    ".java": "java",
    ".jl": "julia",
    ".js": "javascript",
    ".json": "json",
    ".jsx": "javascript",
    ".kt": "kotlin",
    ".lua": "lua",
    ".m": "objc",
    ".ml": "ocaml",
    ".move": "move",
    ".php": "php",
    ".pl": "perl",
    ".proto": "proto",
    ".py": "python",
    ".pyi": "python",
    ".r": "r",
    ".rb": "ruby",
    ".rs": "rust",
    ".scala": "scala",
    ".scm": "scheme",
    ".sh": "bash",
    ".sol": "solidity",
    ".sql": "sql",
    ".svelte": "svelte",
    ".swift": "swift",
    ".tf": "hcl",
    ".toml": "toml",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".vue": "vue",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".zig": "zig",
    ".zsh": "bash",
}

FILENAMES: dict[str, str] = {
    "CMakeLists.txt": "cmake",
    "Dockerfile": "dockerfile",
    "Makefile": "make",
    "makefile": "make",
}

DOC_PREFIXES = ("///", "/**", "//!", "##", '"""', "'''", "--|", "%%")

DEFINITION_TYPES = frozenset(
    {
        "arrow_function",
        "class_declaration",
        "class_definition",
        "class_specifier",
        "constructor_declaration",
        "function_declaration",
        "function_definition",
        "function_expression",
        "function_item",
        "impl_item",
        "interface_declaration",
        "method_declaration",
        "method_definition",
        "module",
        "object_type",
        "struct_item",
        "trait_item",
        "type_alias_declaration",
    }
)


def language_of(path: str) -> str | None:
    name = path.rsplit("/", 1)[-1]
    if name in FILENAMES:
        return FILENAMES[name]
    dot = name.rfind(".")
    if dot < 0:
        return None
    return EXTENSIONS.get(name[dot:].lower())


@cache
def parser_for(language: str):
    from tree_sitter_language_pack import get_parser

    try:
        return get_parser(language)
    except Exception:
        return None


def parse(path: str, data: bytes):
    language = language_of(path)
    if language is None:
        return None, None
    parser = parser_for(language)
    if parser is None:
        return None, language
    try:
        return parser.parse(data), language
    except Exception:
        return None, language


def is_comment(node) -> bool:
    return "comment" in node.type


def is_definition(node) -> bool:
    return node.type in DEFINITION_TYPES


def is_doc_comment(text: str) -> bool:
    return text.lstrip().startswith(DOC_PREFIXES)


def walk(node):
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


IMPORT_TYPES = frozenset(
    {
        "import_statement",
        "import_from_statement",
        "import_declaration",
        "use_declaration",
    }
)

RELATIVE_PY = re.compile(r"^\s*from\s+(\.+)([A-Za-z0-9_.]*)\s+import\s+(.*)$", re.DOTALL)
RELATIVE_JS = re.compile(r"""['"](\.{1,2}/[^'"]*)['"]""")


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
    plain = re.sub(r"[()\s]", "", names).split(",")
    return {_normalize([*base, name.split("as")[0]]) for name in plain if name}


def _javascript(text: str, directory: str) -> set[str]:
    return {
        _normalize([*directory.split("/"), *target.split("/")])
        for target in RELATIVE_JS.findall(text)
    }


def import_targets(path: str, data: bytes) -> set[str]:
    """Repo-relative stems this file imports from inside the repository.

    Covers the toolchains the rules mandate, Python and TypeScript, and only
    relative imports, which are the ones a reading order depends on.
    """
    tree, language = parse(path, data)
    if tree is None or language is None:
        return set()
    directory = path.rsplit("/", 1)[0] if "/" in path else ""

    out: set[str] = set()
    for node in walk(tree.root_node):
        if node.type not in IMPORT_TYPES:
            continue
        text = data[node.start_byte : node.end_byte].decode("utf-8", "replace")
        if language == "python":
            out |= _python(text, directory)
        elif language in {"typescript", "tsx", "javascript"}:
            out |= _javascript(text, directory)
    return {stem for stem in out if stem}
