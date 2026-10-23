"""Extension to grammar, and the one place that knows anything language-specific.

Maps a path to a tree-sitter parser and classifies nodes as comment, docstring or
definition. Every other check reads structure through here, so adding a language is
a single-table change.
"""

from __future__ import annotations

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


def is_docstring(node, language: str | None) -> bool:
    """A string that is the first statement of a Python module, class or function.

    It is the contract of the thing it opens, so it is meaning for the budget and is
    read by the comment audit like any other comment.
    """
    if language != "python" or node.type != "string":
        return False
    parent = node.parent
    if parent is None:
        return False
    first = next((c for c in parent.children if c.is_named and not is_comment(c)), None)
    if first is None or first.id != node.id:
        return False
    if parent.type == "module":
        return True
    enclosing = parent.parent
    return (
        parent.type == "block"
        and enclosing is not None
        and enclosing.type in {"function_definition", "class_definition"}
    )


def walk(node):
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))
