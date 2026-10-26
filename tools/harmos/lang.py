"""Extension to grammar, and the one place that knows anything language-specific.

Maps a path to a tree-sitter parser and classifies nodes as comment, docstring,
definition or test, and reads the allowances written in comments. Every other check
reads structure through here, so adding a language is a single-table change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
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
        "struct_specifier",
        "trait_item",
        "type_alias_declaration",
        "type_definition",
        "union_specifier",
        "enum_specifier",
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
    """The parser for a language named in the tables above. A name the grammar pack
    does not know is a mistake in the table, and it raises."""
    from tree_sitter_language_pack import get_parser

    return get_parser(language)


def parse(path: str, data: bytes):
    language = language_of(path)
    if language is None:
        return None, None
    return parser_for(language).parse(data), language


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


def outermost(root, wanted):
    """The nodes `wanted` accepts, in document order, without their descendants. A Rust
    doc comment holds its marker and its text as child nodes that are comments too, so a
    walk that descended would visit every doc line three times."""
    stack = [root]
    while stack:
        node = stack.pop()
        if wanted(node):
            yield node
            continue
        stack.extend(reversed(node.children))


RUST_TEST_ATTRIBUTE = re.compile(
    rb"#!?\[\s*(cfg\s*\(\s*test\s*\)|test\b|\w+::test\b|rstest\b|bench\b)"
)
SCRIPT_TEST_CALLS = frozenset({"describe", "it", "test", "suite", "bench"})
PYTHON_RUNNERS = (b"unittest.main(", b"doctest.testmod(", b"pytest.main(")
DOCTEST_PROMPT = (">>>", "...")


def _item_after(node):
    following = node.next_named_sibling
    while following is not None and (following.type == "attribute_item" or is_comment(following)):
        following = following.next_named_sibling
    return following


def _rust_tests(root) -> list[tuple[int, int]]:
    spans = []
    for node in walk(root):
        if node.type == "inner_attribute_item" and RUST_TEST_ATTRIBUTE.match(node.text):
            spans.append((root.start_byte, root.end_byte))
        if node.type == "attribute_item" and RUST_TEST_ATTRIBUTE.match(node.text):
            item = _item_after(node)
            spans.append((node.start_byte, (item or node).end_byte))
    return spans


def _script_tests(root) -> list[tuple[int, int]]:
    spans = []
    for node in walk(root):
        if node.type == "expression_statement":
            call = next((c for c in node.children if c.is_named), None)
            if call is not None and call.type == "call_expression":
                callee = call.child_by_field_name("function")
                while callee is not None and callee.type == "member_expression":
                    callee = callee.child_by_field_name("object")
                if callee is not None and callee.text.decode() in SCRIPT_TEST_CALLS:
                    spans.append((node.start_byte, node.end_byte))
        if node.type == "if_statement":
            condition = node.child_by_field_name("condition")
            if condition is not None and b"import.meta.vitest" in condition.text:
                spans.append((node.start_byte, node.end_byte))
    return spans


def _doctest_lines(node) -> list[tuple[int, int]]:
    spans = []
    offset = node.start_byte
    example = False
    for raw in node.text.split(b"\n"):
        text = raw.strip().decode("utf-8", "replace")
        if text.startswith(DOCTEST_PROMPT):
            example = True
            spans.append((offset, offset + len(raw)))
        elif example and text and not text.startswith(('"""', "'''")):
            spans.append((offset, offset + len(raw)))
        else:
            example = False
        offset += len(raw) + 1
    return spans


def _python_tests(root) -> list[tuple[int, int]]:
    spans = []
    for node in walk(root):
        name = node.child_by_field_name("name")
        if (
            node.type == "function_definition"
            and name is not None
            and name.text.startswith(b"test_")
        ):
            whole = (
                node.parent
                if node.parent is not None and node.parent.type == "decorated_definition"
                else node
            )
            spans.append((whole.start_byte, whole.end_byte))
        if node.type == "class_definition" and name is not None:
            bases = node.child_by_field_name("superclasses")
            if name.text.startswith(b"Test") or (bases is not None and b"TestCase" in bases.text):
                spans.append((node.start_byte, node.end_byte))
        if node.type == "if_statement":
            condition = node.child_by_field_name("condition")
            body = node.child_by_field_name("consequence")
            if (
                condition is not None
                and b"__name__" in condition.text
                and body is not None
                and any(runner in body.text for runner in PYTHON_RUNNERS)
            ):
                spans.append((node.start_byte, node.end_byte))
        if node.type == "string":
            spans.extend(_doctest_lines(node))
    return spans


def inline_tests(tree, language: str) -> list[tuple[int, int]]:
    """Byte ranges that are test code wherever they sit in a source file.

    Rust: a `#[cfg(test)]` or `#[test]` item, or a file under `#![cfg(test)]`. Zig: a
    `test` block. TypeScript and JavaScript: a `describe`, `it`, `test`, `suite` or
    `bench` call at statement level, and an `if (import.meta.vitest)` block. Python: a
    function named `test_...`, a class named `Test...` or deriving from `TestCase`, a
    doctest example with its output, and a `__main__` block that calls a test runner.
    """
    root = tree.root_node
    if language == "rust":
        return _rust_tests(root)
    if language == "zig":
        return [(n.start_byte, n.end_byte) for n in walk(root) if n.type == "TestDecl"]
    if language in {"typescript", "tsx", "javascript"}:
        return _script_tests(root)
    if language == "python":
        return _python_tests(root)
    return []


ASSIGNMENTS = frozenset({"assignment", "variable_declarator", "const_item", "static_item"})
LITERALS = frozenset(
    {
        "integer",
        "float",
        "string",
        "concatenated_string",
        "true",
        "false",
        "none",
        "list",
        "tuple",
        "dictionary",
        "set",
        "number",
        "template_string",
        "null",
        "array",
        "object",
        "integer_literal",
        "float_literal",
        "number_literal",
        "char_literal",
        "string_literal",
        "boolean_literal",
        "array_expression",
        "tuple_expression",
    }
)
WRAPPERS = {
    "expression_statement": None,
    "decorated_definition": "definition",
    "export_statement": "declaration",
    "lexical_declaration": None,
    "variable_declaration": None,
    "preproc_if": None,
    "preproc_ifdef": None,
    "preproc_ifndef": None,
    "preproc_else": None,
    "preproc_elif": None,
}


@dataclass(frozen=True)
class Binding:
    """A name bound at module level: what kind of thing it names, the kind of literal it
    holds when it is a value bound to one, the line, and the bytes it spans."""

    name: str
    kind: str
    literal: str
    line: int
    start: int = 0
    end: int = 0


def _unwrapped(node):
    if node.type not in WRAPPERS:
        yield node
        return
    field = WRAPPERS[node.type]
    if field is None:
        condition = node.child_by_field_name("condition")
        for child in node.children:
            if child.is_named and child is not condition:
                yield from _unwrapped(child)
    else:
        inner = node.child_by_field_name(field)
        if inner is not None:
            yield from _unwrapped(inner)


def definitions(tree) -> list:
    """Every module-level definition node, through the wrappers a grammar puts around it."""
    return [
        item
        for top in tree.root_node.children
        for item in _unwrapped(top)
        if is_definition(item) or item.type in ASSIGNMENTS
    ]


DECLARATORS = frozenset(
    {
        "init_declarator",
        "function_declarator",
        "array_declarator",
        "pointer_declarator",
        "parenthesized_declarator",
    }
)
NAMES = frozenset({"identifier", "type_identifier"})
TYPES = frozenset({"struct_specifier", "union_specifier", "enum_specifier", "type_definition"})


def _declared(item):
    """(name, value, kind) for each declarator of a C declaration, definition or typedef,
    found by descending the declarator chain. A chain through a function declarator is
    a function whether or not a body follows, so a prototype and its definition are one
    kind."""
    for declarator in item.children_by_field_name("declarator"):
        node, value, function = declarator, None, item.type == "function_definition"
        while node is not None and node.type in DECLARATORS:
            function = function or node.type == "function_declarator"
            value = value or node.child_by_field_name("value")
            node = node.child_by_field_name("declarator") or next(
                (c for c in node.children if c.is_named), None
            )
        if node is None or node.type not in NAMES:
            continue
        if function:
            yield node, value, "function_definition"
        else:
            yield node, value, "value" if item.type == "declaration" else "type_definition"


def _bound(item):
    """(name, value, kind) for each name a module-level item binds, by its name field, by
    the left side of an assignment, or down a C declarator chain. A C struct, union or
    enum tag is a type name like a typedef, so `typedef struct Dev Dev; struct Dev {...}`
    binds one name to one kind."""
    name = item.child_by_field_name("name")
    if name is None and item.type in ASSIGNMENTS:
        name = item.child_by_field_name("left")
    if name is None and item.child_by_field_name("declarator") is not None:
        yield from _declared(item)
        return
    if name is None or name.type not in NAMES:
        return
    value = item.child_by_field_name("value") or item.child_by_field_name("right")
    while value is not None and value.type == "parenthesized_expression":
        value = next((c for c in value.children if c.is_named), None)
    if item.type in ASSIGNMENTS:
        yield name, value, "value"
    else:
        yield name, value, "type_definition" if item.type in TYPES else item.type


def bindings(tree) -> list[Binding]:
    """Every name bound at module level, through the wrappers a grammar puts around a
    definition. A value bound to a literal records the literal's kind; a value bound to
    an expression records none, since two expressions may well be the same kind of thing."""
    out = []
    for top in tree.root_node.children:
        for item in _unwrapped(top):
            for name, value, kind in _bound(item):
                literal = (
                    value.type
                    if kind == "value" and value is not None and value.type in LITERALS
                    else ""
                )
                out.append(
                    Binding(
                        name.text.decode(),
                        kind,
                        literal,
                        item.start_point[0] + 1,
                        item.start_byte,
                        item.end_byte,
                    )
                )
    return out


ALLOWANCE = re.compile(
    r"harmos:\s*allow\s+(?P<check>[a-z]+)\b(?:[\s:,]|-(?!-))*(?:because\b\s*)?"
    r"(?P<reason>.*?)\s*(?:\*/|-->|\*\)|\"{3})?\s*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Allowance:
    check: str
    reason: str
    first_line: int
    last_line: int


def allowances(tree, data: bytes) -> list[Allowance]:
    """Every `harmos: allow <check> because <reason>` in the file, with the lines it
    covers: the next definition when one follows the comment, otherwise the whole file.
    A file with no grammar is covered whole by an HTML comment carrying the pragma."""
    text = data.decode("utf-8", "replace")
    if tree is None:
        last = text.count("\n") + 1
        return [
            Allowance(found["check"], found["reason"].strip(), 1, last)
            for line in text.splitlines()
            if "<!--" in line and (found := ALLOWANCE.search(line))
        ]
    root = tree.root_node
    out = []
    for node in outermost(root, is_comment):
        found = ALLOWANCE.search(node.text.decode("utf-8", "replace"))
        if not found:
            continue
        target = node.next_named_sibling
        while target is not None and (is_comment(target) or target.type == "attribute_item"):
            target = target.next_named_sibling
        if target is not None and (is_definition(target) or target.type == "decorated_definition"):
            cover = (node.start_point[0] + 1, target.end_point[0] + 1)
        else:
            cover = (1, root.end_point[0] + 1)
        out.append(Allowance(found["check"], found["reason"].strip(), *cover))
    return out
