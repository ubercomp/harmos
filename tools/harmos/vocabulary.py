"""One word, one meaning: a name bound at module level to two kinds of thing.

rules/50-late-binding.md asks for the domain's words and no synonyms, and the reverse
failure is the one a machine can see: one name, two things. A width and a colour both
called FRAME, a rectangle and an index both called FACE. The cheap half is a name bound
in two files of one language to a different kind of definition, or to literals of a
different kind; a semantic collision between two functions of the same name is left to
review, and the purpose says so.
"""

from __future__ import annotations

from collections import defaultdict

from . import lang
from .blobs import Blob, Kind
from .policy import granted
from .result import Finding, Result, judged

PURPOSE = (
    "a name that means two things is a synonym with no checker, and a search for it "
    "finds half the sites; the check sees a name bound to two kinds of thing, not two "
    "meanings behind one kind"
)
KINDS = frozenset({Kind.CODE, Kind.OPTIMIZATION})


def run(policy, blobs: list[Blob]) -> Result:
    code = [b for b in blobs if b.kind in KINDS and b.tree is not None]
    ranges, findings = granted(policy, code, "vocabulary")
    sites: dict[tuple[str, str], list[tuple[str, lang.Binding]]] = defaultdict(list)
    for blob in code:
        allowed = ranges.get(blob.path, [])
        for bound in lang.bindings(blob.tree):
            if any(first <= bound.line <= last for first, last in allowed):
                continue
            sites[(blob.language, bound.name)].append((blob.path, bound))

    for (_language, name), where in sorted(sites.items()):
        shapes = {(bound.kind, bound.literal) for _path, bound in where}
        kinds = {bound.kind for _path, bound in where}
        literals = {bound.literal for _path, bound in where if bound.literal}
        if len(kinds) < 2 and len(literals) < 2:
            continue
        if len({path for path, _bound in where}) < 2 and len(shapes) < 2:
            continue
        by_shape: dict[tuple[str, str], list[str]] = defaultdict(list)
        for path, bound in where:
            by_shape[(bound.kind, bound.literal)].append(f"{path}:{bound.line}")
        what = "; ".join(
            f"{kind}{' of ' + literal if literal else ''} at {places[0]}"
            + (f" and {len(places) - 1} more" if len(places) > 1 else "")
            for (kind, literal), places in sorted(by_shape.items())
        )
        findings.append(Finding(where=name, what=what, kind="two meanings"))

    return judged(
        "vocabulary",
        PURPOSE,
        findings,
        f"{len(findings)} name(s) bound to two kinds of thing",
        "one word, one meaning",
        "rename one of them for what it is; if the two are the same concept, bind it "
        "once and import it",
    )
