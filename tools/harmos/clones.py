"""Duplicated structure, and what the duplication is.

Identifiers and literals are normalized away, so two copies that were renamed still
match. Every group prints the shared shape, because the point is not to report a
number but to make the missing concept visible.

Duplication is the specific failure of code written through a context window: the
copy you did not retrieve does not get edited.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import blake2b

from . import lang
from .report import Finding, Result
from .source import Blob, matches

PURPOSE = (
    "a model that retrieves one copy edits it and never sees the other, so duplicated "
    "structure is where the next wrong answer comes from"
)


@dataclass(frozen=True)
class Span:
    path: str
    first_line: int
    last_line: int
    size: int
    kind: str

    def __str__(self) -> str:
        return f"{self.path}:{self.first_line}-{self.last_line}"

    def contains(self, other: Span) -> bool:
        return (
            self.path == other.path
            and self.first_line <= other.first_line
            and self.last_line >= other.last_line
        )


def named(node):
    return [child for child in node.children if child.is_named]


def postorder(root):
    order = []
    stack = [(root, False)]
    while stack:
        node, done = stack.pop()
        if done:
            order.append(node)
            continue
        stack.append((node, True))
        for child in named(node):
            stack.append((child, False))
    return order


def digest(parts: list[str]) -> str:
    return blake2b("|".join(parts).encode(), digest_size=8).hexdigest()


def analyse(blob: Blob, min_nodes: int):
    tree, language = lang.parse(blob.path, blob.data)
    if tree is None:
        return [], []

    sizes: dict[int, int] = {}
    prints: dict[int, str] = {}
    candidates = []
    definitions = []

    for node in postorder(tree.root_node):
        children = named(node)
        sizes[node.id] = 1 + sum(sizes[c.id] for c in children)
        prints[node.id] = digest([node.type, *(prints[c.id] for c in children)])

        size = sizes[node.id]
        span = Span(
            path=blob.path,
            first_line=node.start_point[0] + 1,
            last_line=node.end_point[0] + 1,
            size=size,
            kind=node.type,
        )
        if size >= min_nodes:
            candidates.append((prints[node.id], span, node))
        if lang.is_definition(node) and size >= min_nodes // 2:
            definitions.append((span, node, language))

    return candidates, definitions


def skeleton(node, depth: int = 3, budget: int = 240) -> str:
    def walk(current, level):
        if level > depth:
            return "..."
        children = named(current)
        if not children or level == depth:
            return current.type
        inner = " ".join(walk(child, level + 1) for child in children[:6])
        if len(children) > 6:
            inner += " ..."
        return f"({current.type} {inner})"

    text = walk(node, 0)
    return text if len(text) <= budget else text[: budget - 3] + "..."


def excerpt(blob: Blob, node, max_lines: int = 10) -> str:
    raw = blob.data[node.start_byte : node.end_byte].decode("utf-8", "replace")
    lines = raw.splitlines()
    indent = min(
        (len(line) - len(line.lstrip()) for line in lines if line.strip()),
        default=0,
    )
    trimmed = [line[indent:] for line in lines[:max_lines]]
    if len(lines) > max_lines:
        trimmed.append(f"... {len(lines) - max_lines} more lines")
    return "\n".join(trimmed)


def describe(blob: Blob, node) -> str:
    return "\n".join(
        [
            f"shape: {skeleton(node)}",
            "first instance:",
            *(f"  {line}" for line in excerpt(blob, node).splitlines()),
        ]
    )


def trigrams(node) -> frozenset[tuple[str, str, str]]:
    types = [child.type for child in lang.walk(node) if child.is_named]
    return frozenset(zip(types, types[1:], types[2:], strict=False))


def jaccard(left: frozenset, right: frozenset) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def exact_groups(candidates, cfg) -> list[Finding]:
    buckets: dict[str, list[tuple[Span, object, Blob]]] = defaultdict(list)
    for fingerprint, span, node, blob in candidates:
        buckets[fingerprint].append((span, node, blob))

    groups = [
        (members[0][0].size, fingerprint, members)
        for fingerprint, members in buckets.items()
        if len({str(span) for span, _, _ in members}) > 1
    ]
    groups.sort(key=lambda item: -item[0])

    accepted: list[Span] = []
    findings: list[Finding] = []
    for size, _fingerprint, members in groups:
        spans = [span for span, _, _ in members]
        if all(any(seen.contains(span) for seen in accepted) for span in spans):
            continue
        accepted.extend(spans)

        span, node, blob = members[0]
        findings.append(
            Finding(
                where=f"{len(members)} copies, {size} nodes",
                what=", ".join(str(s) for s in spans[:6])
                + (f", +{len(spans) - 6} more" if len(spans) > 6 else ""),
                detail=describe(blob, node),
                kind=f"identical {span.kind}",
            )
        )
    return findings


def similar_pairs(definitions, cfg, covered: set[str]) -> list[Finding]:
    sized = [
        (span, node, blob, trigrams(node))
        for span, node, blob, _language in definitions
        if span.last_line - span.first_line + 1 >= cfg.clone_min_similar_lines
    ]
    sized.sort(key=lambda item: item[0].size)

    findings: list[Finding] = []
    reported: set[str] = set()
    for index, (span, node, blob, shape) in enumerate(sized):
        if str(span) in covered or str(span) in reported:
            continue
        for other_span, _other_node, _other_blob, other_shape in sized[index + 1 :]:
            if other_span.size > span.size * 1.6:
                break
            if other_span.path == span.path and span.contains(other_span):
                continue
            if str(other_span) in covered:
                continue
            score = jaccard(shape, other_shape)
            if score < cfg.clone_similarity:
                continue
            reported.update({str(span), str(other_span)})
            findings.append(
                Finding(
                    where=f"{score:.0%} similar",
                    what=f"{span} and {other_span}",
                    detail=describe(blob, node),
                    kind=f"near-identical {span.kind}",
                )
            )
            break
    return findings


def run(cfg, blobs: list[Blob]) -> Result:
    candidates = []
    definitions = []
    for blob in blobs:
        if matches(blob.path, cfg.tests) or matches(blob.path, cfg.generated):
            continue
        if matches(blob.path, cfg.docs):
            continue
        if matches(blob.path, cfg.allow_clones):
            continue
        found, defs = analyse(blob, cfg.clone_min_nodes)
        candidates.extend((f, s, n, blob) for f, s, n in found)
        definitions.extend((s, n, blob, language) for s, n, language in defs)

    identical = exact_groups(candidates, cfg)
    covered = {
        location.strip()
        for finding in identical
        for location in finding.what.replace(", +", ",").split(",")
    }
    near = similar_pairs(definitions, cfg, covered)

    findings = identical + near
    ok = len(findings) <= cfg.clone_max_groups

    headline = (
        f"{len(identical)} identical, {len(near)} near-identical"
        if findings
        else "no duplicated structure"
    )

    return Result(
        name="clones",
        purpose=PURPOSE,
        ok=ok,
        headline=headline,
        findings=findings,
        table=[("groups", f"{len(findings)} / {cfg.clone_max_groups}")],
        advice=(
            "read the printed shape, name the concept the copies share, write it once "
            "and call it from both sites. If the similarity is coincidental, say so in "
            "the commit message and add the narrowest entry to clones.allow"
        ),
    )
