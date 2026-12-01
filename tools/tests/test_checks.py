import re
import sys
import textwrap
from collections import Counter
from pathlib import Path

import pytest
from tree_sitter_language_pack import Error as GrammarError

from harmos import (
    amendments,
    blobs,
    budget,
    cli,
    clones,
    commands,
    comments,
    dead,
    description,
    exposition,
    generate,
    guide,
    lang,
    links,
    message,
    sources,
    stealth,
    survey,
    vocabulary,
)
from harmos.blobs import Blob, Kind
from harmos.policy import EXTERNAL, Command, Policy, template
from harmos.policy import load as load_policy
from harmos.result import render


def policy_with(**overrides) -> Policy:
    policy = Policy(root=Path("/nonexistent"))
    for key, value in overrides.items():
        setattr(policy, key, value)
    return policy


def blob(path: str, text: str, policy: Policy | None = None) -> Blob:
    return blobs.blob(path, text.encode(), policy or policy_with())


def test_kind_is_decided_once_by_precedence():
    policy = policy_with(optimization=["src/cache.py"], generated=["src/gen.py"])
    assert blobs.kind("tests/test_a.py", policy) is Kind.TEST
    assert blobs.kind("README.md", policy) is Kind.DOC
    assert blobs.kind("src/gen.py", policy) is Kind.GENERATED
    assert blobs.kind("src/cache.py", policy) is Kind.OPTIMIZATION
    assert blobs.kind("src/a.py", policy) is Kind.CODE


def test_blob_is_parsed_once_and_carries_its_tree():
    parsed = blob("src/a.py", "x = 1\n")
    assert parsed.language == "python"
    assert parsed.tree is not None
    assert blob("notes.unknownext", "hello\n").tree is None


def test_checks_agree_on_which_kinds_count():
    assert clones.KINDS == guide.KINDS == {Kind.CODE, Kind.OPTIMIZATION}
    assert clones.KINDS | {Kind.TEST} == comments.KINDS
    assert clones.KINDS | {Kind.DOC} == links.KINDS
    assert {Kind.DOC} == clones.PROSE_KINDS


def kinds(result) -> set[str]:
    return {finding.kind for finding in result.findings}


def at(result, needle: str):
    return [f for f in result.findings if needle in f.where or needle in f.what]


MEANING = """\
import sys


def total(values):
    # sums the values because the caller needs a running count
    return sum(values) + len(sys.argv)
"""


def test_budget_counts_meaning_not_comments_or_blanks():
    result = budget.run(policy_with(), [blob("src/a.py", MEANING)])
    assert result.ok
    assert ("python", "3") in result.table


def test_budget_counts_trailing_comment_lines_as_meaning():
    text = "x = 1  # because the protocol requires a non-zero seed\n"
    count = budget.measure(blob("src/a.py", text))
    assert (count.meaning, count.comments, count.language) == (1, 0, "python")


PATCH_TEXT = """\
subsystem: what the change does

Why it is needed, in prose that is the change's description.
---
 drivers/x.c | 4 +++-
 1 file changed, 3 insertions(+), 1 deletion(-)

diff --git a/drivers/x.c b/drivers/x.c
--- a/drivers/x.c
+++ b/drivers/x.c
@@ -1,4 +1,6 @@
 int keep(void)
-int gone(void)
+int added(void)
+/* why the added line is there */
+
+++count;
 }
"""


def test_budget_counts_a_patch_by_the_lines_it_adds_and_its_message():
    count = budget.measure(blob("deps/0001-x.patch", PATCH_TEXT))
    assert (count.meaning, count.comments, count.language) == (2 + 2, 1, "patch")


def test_budget_fails_over_the_limit():
    text = "".join(f"x{n} = {n}\n" for n in range(50))
    result = budget.run(policy_with(lines=10), [blob("src/a.py", text)])
    assert not result.ok
    assert "over" in kinds(result)


def test_budget_counts_docs_and_exempts_tests():
    policy = policy_with(optimization=["src/cache.py"])
    blobs = [
        blob("src/a.py", "a = 1\n", policy),
        blob("src/cache.py", "b = 2\n", policy),
        blob("tests/test_a.py", "c = 3\n", policy),
        blob("README.md", "# hello\n", policy),
    ]
    result = budget.run(policy, blobs)
    rows = dict(result.table)
    assert rows["--- meaning"].startswith("2 /")
    assert rows["--- of which documentation"] == "1"
    assert rows["--- optimization"].startswith("1 /")
    assert rows["--- tests by path (uncounted)"] == "1"
    assert rows["documentation"] == "1"


SPURIOUS = """\
# ---------------------------------
# imports
import os

# Returns the name
def name(user):
    # get the name
    return user.name

# we changed this from the old lookup to the new one
def path(user):
    # print(user)
    # os.stat(user.home).st_size
    return os.path.join(user.home, "x")

# TODO clean this up
def size(user):
    return 1
"""


def test_comments_detects_every_spurious_category():
    result = comments.run(policy_with(max_comment_ratio=1.0), [blob("src/a.py", SPURIOUS)])
    assert not result.ok
    found = kinds(result)
    assert "label" in found
    assert "history" in found
    assert "commented-out-code" in found
    assert "todo-without-reference" in found
    assert found & {"restates-code", "obvious"}


KEEPERS = '''\
# SPDX-License-Identifier: MIT
"""The module contract: what this maps to what, and what it guarantees."""

import os  # noqa: F401


def seed(value):
    # must stay non-zero because the upstream protocol rejects a zero seed
    # see RFC 8446 section 4.1.2
    return value or 1


def widen(path):
    # https://example.invalid/bug/41 describes why this cannot use realpath
    return path
'''


def test_comments_keeps_pragmas_licences_and_reasons():
    result = comments.run(policy_with(max_comment_ratio=1.0), [blob("src/a.py", KEEPERS)])
    assert result.ok, [vars(f) for f in result.findings]


DOCSTRINGS = '''\
"""Previously this used a regex; we changed it to the syntax tree."""

import os


def name(user):
    """Returns the name."""
    return user.name


class Store:
    """Maps a key to the value last written under it; raises KeyError when absent."""

    def fetch(self, key):
        """Get the value."""
        return self.values[key]
'''


def test_comments_audit_docstrings_like_comments():
    result = comments.run(policy_with(max_comment_ratio=1.0), [blob("src/a.py", DOCSTRINGS)])
    assert [(f.where, f.kind) for f in result.findings] == [
        ("src/a.py:1", "history"),
        ("src/a.py:7", "obvious"),
        ("src/a.py:15", "obvious"),
    ]


def test_docstrings_are_meaning_for_the_budget():
    count = budget.measure(blob("src/a.py", DOCSTRINGS))
    assert (count.meaning + count.tests, count.comments, count.docstrings) == (10, 0, 4)


def test_comments_fails_on_ratio_alone():
    text = "\n".join(["# because the invariant demands it"] * 30 + ["x = 1"]) + "\n"
    result = comments.run(policy_with(), [blob("src/a.py", text)])
    assert not result.ok
    assert "ratio" in result.headline


def test_comments_ignores_documentation_files():
    result = comments.run(policy_with(), [blob("docs/DESIGN.md", "<!-- we changed this -->\n")])
    assert result.ok


def test_comments_scope_limits_findings_to_changed_files():
    blobs = [blob("src/a.py", SPURIOUS), blob("src/b.py", SPURIOUS)]
    everywhere = comments.run(policy_with(max_comment_ratio=1.0), blobs, scope=None)
    narrowed = comments.run(policy_with(max_comment_ratio=1.0), blobs, scope={"src/a.py"})
    assert len(narrowed.findings) * 2 == len(everywhere.findings)


COPY_A = """\
def apply_discount(order, rate):
    if rate < 0:
        raise ValueError("rate")
    subtotal = sum(line.price * line.quantity for line in order.lines)
    discount = subtotal * rate
    total = subtotal - discount
    order.total = total
    return total
"""

COPY_B = """\
def apply_surcharge(invoice, factor):
    if factor < 0:
        raise ValueError("factor")
    base = sum(row.amount * row.count for row in invoice.rows)
    extra = base * factor
    result = base - extra
    invoice.result = result
    return result
"""

COPY_TS = """\
export function applyDiscount(order: Order, rate: number): number {
  if (rate < 0) {
    throw new Error("rate");
  }
  const subtotal = order.lines.reduce((a, l) => a + l.price * l.quantity, 0);
  const total = subtotal - subtotal * rate;
  order.total = total;
  return total;
}
"""


def test_clones_finds_renamed_copies_across_files():
    policy = policy_with(clone_min_nodes=20)
    result = clones.run(policy, [blob("src/a.py", COPY_A), blob("src/b.py", COPY_B)])
    assert not result.ok
    assert any(k.startswith("same shape") for k in kinds(result))
    assert at(result, "src/a.py")


def test_similarity_weighs_repetition_and_length():
    assert clones.jaccard(Counter({"a": 3, "b": 1}), Counter({"a": 1, "b": 1})) == 0.5
    assert clones.jaccard(Counter({"a": 1}), Counter()) == 0.0


NEAR = """\
def settle_{n}(order, rate):
    if rate < 0:
        raise ValueError("rate")
    subtotal = sum(line.price * line.quantity for line in order.lines)
    discount = subtotal * rate
    total = subtotal - discount
    order.total = total
    order.audit.append(("discount", rate))
    order.updated = clock.now()
    log.info("discount %s", total)
    {extra}
    order.save()
    return total
"""


def test_clones_report_three_near_copies_as_one_group():
    extras = ["order.flag = True", "notify(order)", "order.count += 1"]
    blobs = [blob(f"src/{n}.py", NEAR.format(n=n, extra=extra)) for n, extra in enumerate(extras)]
    result = clones.run(policy_with(clone_min_nodes=60), blobs)
    similar = [f for f in result.findings if f.kind.startswith("similar shape")]
    assert len(similar) == 1
    assert similar[0].where.startswith("3 copies")
    assert all(f"src/{n}.py" in similar[0].what for n in range(3))


def test_clones_prints_the_shared_shape_and_an_excerpt():
    policy = policy_with(clone_min_nodes=20)
    result = clones.run(policy, [blob("src/a.py", COPY_A), blob("src/b.py", COPY_B)])
    detail = result.findings[0].detail
    assert "shape: (" in detail
    assert "first instance:" in detail
    assert "apply_discount" in detail or "subtotal" in detail


def test_clones_is_quiet_on_distinct_code():
    policy = policy_with(clone_min_nodes=20)
    distinct = "def f(a):\n    return a\n"
    result = clones.run(policy, [blob("src/a.py", COPY_A), blob("src/b.py", distinct)])
    assert result.ok


def test_clones_honour_an_allowance_written_at_the_site():
    policy = policy_with(clone_min_nodes=20)
    reasoned = "# harmos: allow clones because surcharges will diverge from discounts\n" + COPY_B
    assert clones.run(policy, [blob("src/a.py", COPY_A), blob("src/b.py", reasoned)]).ok

    bare = "# harmos: allow clones\n" + COPY_B
    result = clones.run(policy, [blob("src/a.py", COPY_A), blob("src/b.py", bare)])
    assert not result.ok
    assert ("src/b.py:1", "allowance") in {(f.where, f.kind) for f in result.findings}
    assert any(k.startswith("same shape") for k in kinds(result))


def test_prose_allowance_covers_the_whole_document():
    note = "<!-- harmos: allow clones because the table is quoted from the rule -->\n"
    blobs = [
        blob("rules/a.md", "# A\n\nAn introduction long enough to count.\n\n" + TABLE),
        blob("skills/x/SKILL.md", note + "# X\n\n" + TABLE),
    ]
    assert clones.run(policy_with(), blobs).ok


def test_comments_honour_a_file_allowance():
    text = "# harmos: allow comments because this file is a transcript kept verbatim\n" + SPURIOUS
    assert comments.run(policy_with(max_comment_ratio=2.0), [blob("src/a.py", text)]).ok
    bare = "# harmos: allow comments\n" + SPURIOUS
    assert "allowance" in kinds(
        comments.run(policy_with(max_comment_ratio=2.0), [blob("src/a.py", bare)])
    )


def test_clones_skips_tests_and_docs():
    policy = policy_with(clone_min_nodes=20)
    result = clones.run(policy, [blob("tests/test_a.py", COPY_A), blob("tests/test_b.py", COPY_B)])
    assert result.ok


@pytest.mark.parametrize(
    ("path", "text", "language"),
    [
        ("a.ts", "const x: number = 1;\n", "typescript"),
        ("a.rs", "fn main() { let x = 1; }\n", "rust"),
        ("a.go", "package main\n", "go"),
        ("a.move", "module a::b { }\n", "move"),
        ("a.sol", "contract A { }\n", "solidity"),
        ("a.erl", "-module(a).\n", "erlang"),
    ],
)
def test_budget_identifies_many_languages(path, text, language):
    assert budget.measure(blob(path, text)).language == language


def test_typescript_comments_and_clones_work():
    spurious = "// imports\nimport x from 'y';\n// we renamed this from z\nconst a = x;\n"
    result = comments.run(policy_with(max_comment_ratio=1.0), [blob("src/a.ts", spurious)])
    assert {"label", "history"} <= kinds(result)

    policy = policy_with(clone_min_nodes=20)
    pair = clones.run(policy, [blob("src/a.ts", COPY_TS), blob("src/b.ts", COPY_TS)])
    assert not pair.ok


def test_a_language_the_grammar_pack_lacks_raises():
    with pytest.raises(GrammarError):
        lang.parser_for("klingon")


def test_unknown_extension_counts_lines_without_a_grammar():
    count = budget.measure(blob("a.unknownext", "hello\n\n"))
    assert (count.meaning, count.comments, count.language) == (1, 0, "other")


SCRIPT_HEADER = '''#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""A script."""

x = 1
'''


def test_comments_keeps_shebang_and_inline_script_metadata():
    result = comments.run(policy_with(max_comment_ratio=5.0), [blob("run.py", SCRIPT_HEADER)])
    assert not result.findings, [vars(f) for f in result.findings]
    assert result.ok


RULE_A = "---\nsummary: first thing\n---\n# A\n"
RULE_B = "---\nsummary: second thing\n---\n# B\n"
TARGET = "# Doc\n\n<!-- generated: rules -->\nstale\n<!-- /generated -->\n\ntail\n"

RULES_SPEC = {
    "name": "rules",
    "into": "README.md",
    "source": "rules/*.md",
    "header": ["| file | summary |", "|---|---|"],
    "line": "| `{file}` | {summary} |",
}


def generated_setup(target=TARGET, spec=None):
    policy = policy_with(generate=[dict(spec or RULES_SPEC)])
    blobs = [
        blob("rules/a.md", RULE_A),
        blob("rules/b.md", RULE_B),
        blob("README.md", target),
    ]
    return policy, blobs


def test_generate_detects_drift():
    policy, blobs = generated_setup()
    result = generate.run(policy, blobs)
    assert not result.ok
    assert result.findings[0].where == "README.md"


def test_generate_renders_rows_from_frontmatter():
    policy, blobs = generated_setup()
    _before, after = generate.proposed(policy, blobs)["README.md"]
    assert "| `a.md` | first thing |" in after
    assert "| `b.md` | second thing |" in after
    assert "stale" not in after
    assert after.startswith("# Doc\n")
    assert after.endswith("tail\n")


def test_generate_is_idempotent_and_a_fixpoint():
    policy, blobs = generated_setup()
    _before, once = generate.proposed(policy, blobs)["README.md"]

    settled = [b for b in blobs if b.path != "README.md"] + [blob("README.md", once)]
    before_twice, twice = generate.proposed(policy, settled)["README.md"]
    assert twice == once
    assert before_twice == once
    assert generate.run(policy, settled).ok


def test_generate_preserves_text_outside_the_region():
    policy, blobs = generated_setup(
        target="head\n<!-- generated: rules -->\n<!-- /generated -->\nmiddle\nend\n"
    )
    _before, after = generate.proposed(policy, blobs)["README.md"]
    assert after.startswith("head\n")
    assert after.endswith("middle\nend\n")


def test_generate_reports_a_missing_region_instead_of_crashing():
    policy, blobs = generated_setup(target="# Doc\nno markers here\n")
    result = generate.run(policy, blobs)
    assert not result.ok
    assert "region" in result.findings[0].what


def test_generate_names_the_file_missing_a_field():
    policy, blobs = generated_setup()
    blobs.append(blob("rules/c.md", "# C with no frontmatter\n"))
    result = generate.run(policy, blobs)
    assert not result.ok
    assert "rules/c.md" in result.findings[0].what
    assert "summary" in result.findings[0].what


def test_generate_reports_a_spec_matching_nothing():
    policy = policy_with(generate=[{**RULES_SPEC, "source": "nowhere/*.md"}])
    result = generate.run(policy, [blob("README.md", TARGET)])
    assert not result.ok
    assert "no files" in result.findings[0].what


def test_generate_applies_two_specs_to_one_file():
    target = (
        "<!-- generated: rules -->\n<!-- /generated -->\n"
        "<!-- generated: skills -->\n<!-- /generated -->\n"
    )
    policy = policy_with(
        generate=[
            dict(RULES_SPEC),
            {
                "name": "skills",
                "into": "README.md",
                "source": "skills/*/SKILL.md",
                "line": "| `{name}` | {summary} |",
            },
        ]
    )
    blobs = [
        blob("rules/a.md", RULE_A),
        blob("skills/go/SKILL.md", "---\nname: go\nsummary: when to go\n---\n# Go\n"),
        blob("README.md", target),
    ]
    _before, after = generate.proposed(policy, blobs)["README.md"]
    assert "| `a.md` | first thing |" in after
    assert "| `go` | when to go |" in after


def test_generate_is_quiet_with_no_specs():
    assert generate.run(policy_with(), []).ok


def test_import_targets_resolve_relative_python_and_javascript():
    assert guide.import_targets(blob("tools/x/a.py", "from .budget import measure\n")) == {
        "tools/x/budget"
    }
    grouped = "from . import (\n    measure,\n    base as b,\n)\n"
    assert guide.import_targets(blob("tools/x/a.py", grouped)) == {
        "tools/x/measure",
        "tools/x/base",
    }
    assert guide.import_targets(blob("pkg/sub/x.py", "from ..top import y\n")) == {"pkg/top"}
    scripts = "import { f } from './b';\nimport g from '../c/d';\n"
    assert guide.import_targets(blob("src/a.ts", scripts)) == {"src/b", "c/d"}


def test_guide_requires_coverage_and_order():
    blobs = [
        blob("GUIDE.md", "Read `src/a.py` then `src/b.py`.\n"),
        blob("src/a.py", "from .b import x\n"),
        blob("src/b.py", "x = 1\n"),
        blob("src/c.py", "y = 2\n"),
    ]
    result = guide.run(policy_with(), blobs)
    assert not result.ok
    assert {(f.where, f.kind) for f in result.findings} == {
        ("src/a.py", "out-of-order"),
        ("src/c.py", "uncovered"),
    }


def test_guide_passes_when_the_order_follows_the_imports():
    blobs = [
        blob("GUIDE.md", "Read `src/b.py` then `src/a.py`.\n"),
        blob("src/a.py", "from .b import x\n"),
        blob("src/b.py", "x = 1\n"),
    ]
    assert guide.run(policy_with(), blobs).ok


def test_guide_reports_a_missing_guide_and_honours_exemptions():
    assert "missing" in kinds(guide.run(policy_with(), [blob("src/a.py", "x = 1\n")]))
    blobs = [blob("GUIDE.md", "Nothing to read.\n"), blob("src/a.py", "x = 1\n")]
    assert guide.run(policy_with(guide_exempt=["src/a.py"]), blobs).ok


def test_name_status_reads_every_entry_and_renames_by_new_name():
    listing = "A\0src/new.py\0M\0src/old.py\0R100\0src/from.py\0src/to.py\0D\0gone.py\0"
    assert blobs.name_status(listing) == [
        ("A", "src/new.py"),
        ("M", "src/old.py"),
        ("R100", "src/to.py"),
        ("D", "gone.py"),
    ]


def test_guide_co_change_accepts_a_modified_guide_or_an_exempt_file(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "GUIDE.md").write_text("Read `a.py`.\n")
    (tmp_path / "a.py").write_text("x = 1\n")
    blobs.git(tmp_path, "add", "GUIDE.md", "a.py")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    (tmp_path / "b.py").write_text("y = 2\n")
    blobs.git(tmp_path, "add", "b.py")
    policy = policy_with(root=tmp_path)
    before = [
        blobs.blob(p, (tmp_path / p).read_bytes(), policy) for p in ("GUIDE.md", "a.py", "b.py")
    ]
    assert "stale" in kinds(guide.run(policy, before, staged=True))
    assert guide.run(policy_with(root=tmp_path, guide_exempt=["b.py"]), before, staged=True).ok
    (tmp_path / "GUIDE.md").write_text("Read `a.py` then `b.py`.\n")
    blobs.git(tmp_path, "add", "GUIDE.md")
    after = [
        blobs.blob(p, (tmp_path / p).read_bytes(), policy) for p in ("GUIDE.md", "a.py", "b.py")
    ]
    assert guide.run(policy, after, staged=True).ok


def test_links_reports_dangling_references_only_for_declared_patterns():
    policy = policy_with(must_resolve=["rules/*.md", "src/*"])
    blobs = [
        blob("rules/a.md", "See `rules/b.md`, `src/x.py`, `src/` and `other/z.md`.\n"),
        blob("rules/b.md", "# B\n"),
        blob("src/y.py", "x = 1\n"),
    ]
    result = links.run(policy, blobs)
    assert [(f.where, f.what) for f in result.findings] == [
        ("rules/a.md:1", "src/x.py does not exist")
    ]
    assert links.run(policy_with(), blobs).ok


def test_an_excluded_tracked_file_is_not_dangling(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "vendored").mkdir()
    (tmp_path / "vendored" / "lib.c").write_text("int f(void) { return 1; }\n")
    (tmp_path / "GUIDE.md").write_text("# Guide\n\n`vendored/lib.c` is vendored.\n")
    (tmp_path / "harmos.toml").write_text(
        '[paths]\nexclude = ["/vendored/lib.c"]\n[links]\nmust_resolve = ["vendored/*.c"]\n'
    )
    blobs.git(tmp_path, "add", "-A")
    policy = load_policy(tmp_path)
    for staged in (False, True):
        collected = blobs.collect(tmp_path, policy, staged=staged)
        assert "vendored/lib.c" not in {b.path for b in collected}
        assert not links.run(policy, collected).ok
        assert links.run(policy, collected, blobs.listing(tmp_path, staged)).ok
    assert cli.main(["links", "--path", str(tmp_path)]) == 0


FORMATTER = (
    f"{sys.executable} -c \"import pathlib; p = pathlib.Path('a.py'); "
    "p.write_text(p.read_text().replace('x=1', 'x = 1'))\""
)


def test_format_step_judges_the_index_not_the_working_tree(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    file = tmp_path / "a.py"
    policy = policy_with(root=tmp_path, commands={"format": [Command(FORMATTER)]})

    file.write_text("x=1\n")
    blobs.git(tmp_path, "add", "a.py")
    result = commands.run(policy, "format", staged=True)
    assert [(f.where, f.kind) for f in result.findings] == [("a.py", "re-stage")]

    blobs.git(tmp_path, "add", "a.py")
    assert commands.run(policy, "format", staged=True).ok

    file.write_text("x=1\n")
    assert commands.run(policy, "format", staged=True).ok

    file.write_text("x=1\n")
    blobs.git(tmp_path, "add", "a.py")
    file.write_text("x = 1\n")
    assert not commands.run(policy, "format", staged=True).ok

    file.write_text("x=1\n")
    assert not commands.run(policy, "format", staged=False).ok
    assert commands.run(policy, "format", staged=False).ok


FORMATTER_ALL = (
    f"{sys.executable} -c \"import pathlib; [p.write_text(p.read_text().replace('x=1', 'x = 1')) "
    "for p in pathlib.Path('.').glob('*.py')]\""
)


def test_the_format_step_names_what_it_rewrote_outside_the_index(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    policy = policy_with(root=tmp_path, commands={"format": [Command(FORMATTER_ALL)]})
    (tmp_path / "a.py").write_text("x = 1\n")
    blobs.git(tmp_path, "add", "a.py")
    (tmp_path / "b.py").write_text("x=1\n")
    result = commands.run(policy, "format", staged=True)
    assert result.ok
    assert ("b.py", "reformatted, not staged") in result.table
    assert (tmp_path / "b.py").read_text() == "x = 1\n"
    assert commands.run(policy, "format", staged=True).table == []


TABLE = (
    "| weak, and common | strong, and available |\n"
    "|---|---|\n"
    "| tune a constant, raise a limit, add a retry | change who sees what, and when |\n"
    "| add a cache or queue to absorb the problem | change the rule that permits the problem |\n"
    "| reorganise the files | name the concept that was missing |\n"
)


def test_clones_report_repeated_prose_across_documents():
    blobs = [
        blob("rules/a.md", "# A\n\nAn introduction long enough to count.\n\n" + TABLE),
        blob("skills/x/SKILL.md", "# X\n\n" + TABLE + "\nA closing line long enough to count.\n"),
    ]
    result = clones.run(policy_with(), blobs)
    assert not result.ok
    assert [(f.where, f.what, f.kind) for f in result.findings] == [
        ("4 lines", "rules/a.md:5-9 and skills/x/SKILL.md:3-7", "repeated prose")
    ]


def test_clones_ignore_prose_runs_shorter_than_the_minimum():
    short = (
        "| weak | strong |\n|---|---|\n| tune a constant, raise a limit | change who sees what |\n"
    )
    assert clones.run(policy_with(), [blob("a.md", short), blob("b.md", short)]).ok


def test_readme_lists_the_steps_in_their_run_order():
    readme = (Path(__file__).parents[2] / "README.md").read_text()
    section = readme.split("## The checks", 1)[1].split("\n## ", 1)[0]
    assert re.findall(r"^\| `([a-z]+)` \|", section, re.MULTILINE) == list(cli.STEPS)


def test_changed_values_reports_each_moved_key():
    before = "[budget]\nlines = 20000\n[paths]\nexclude = []\n"
    after = "[budget]\nlines = 25000\n[paths]\nexclude = ['vendor']\n[clones]\nmin_nodes = 40\n"
    assert amendments.changed_values(before, after) == [
        ("budget.lines", 20000, 25000),
        ("clones.min_nodes", None, 40),
        ("paths.exclude", [], ["vendor"]),
    ]


def test_patterns_anchor_with_a_leading_slash():
    assert blobs.matches("templates/harmos.toml", ["harmos.toml"])
    assert not blobs.matches("templates/harmos.toml", ["/harmos.toml"])
    assert blobs.matches("harmos.toml", ["/harmos.toml"])
    assert blobs.matches("build/x.o", ["/build"])
    assert not blobs.matches("src/build/x.o", ["/build"])


def test_amendments_govern_the_policy_and_the_hook_by_construction(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    blobs.git(tmp_path, "config", "core.hooksPath", ".git-hooks")
    (tmp_path / "harmos.toml").write_text("[budget]\nlines = 20000\n")
    blobs.git(tmp_path, "add", "harmos.toml")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    (tmp_path / "harmos.toml").write_text("[budget]\nlines = 25000\n")
    for path, text in {
        ".git-hooks/pre-commit": "#!/bin/sh\nexec harmos check --staged\n",
        "rules/x.md": "# x\n",
        "templates/harmos.toml": "[budget]\n",
        "src.py": "# harmos: allow clones because the fixture mirrors production\nx = 1\n",
    }.items():
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).write_text(text)
    blobs.git(tmp_path, "add", "-A")

    result = amendments.run(policy_with(root=tmp_path, amendments=["rules/*"]), True)
    assert result.ok
    assert [(f.where, f.what) for f in result.findings] == [
        (".git-hooks/pre-commit", "governed path changed"),
        ("harmos.toml", "governed path changed"),
        ("rules/x.md", "governed path changed"),
        ("harmos.toml:budget.lines", "20000 -> 25000"),
        ("src.py:1", "allow clones: the fixture mirrors production"),
        ("harmos.toml:budget.lines", "25000 here, 20000 in the template"),
    ]
    silent = amendments.run(policy_with(root=tmp_path, amendments=[]), True)
    assert [f.where for f in silent.findings] == [
        ".git-hooks/pre-commit",
        "harmos.toml",
        "harmos.toml:budget.lines",
        "src.py:1",
        "harmos.toml:budget.lines",
    ]

    (tmp_path / "rules" / "untracked.md").write_text("# new rule\n")
    unstaged = amendments.run(policy_with(root=tmp_path, amendments=["rules/*"]), False)
    assert "rules/untracked.md" in [f.where for f in unstaged.findings]


def test_amendments_read_a_binary_change_without_failing(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text("[budget]\nlines = 20000\n")
    blobs.git(tmp_path, "add", "harmos.toml")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    (tmp_path / "tone.mp3").write_bytes(b"\xff\xfb\x90\x00" * 64)

    result = amendments.run(policy_with(root=tmp_path, amendments=[]), False)
    assert result.ok
    assert "tone.mp3" not in [f.where.split(":")[0] for f in result.findings]


INLINE_TESTS = {
    "a.rs": (
        "fn a() {}\n#[cfg(test)]\nmod tests {\n    use super::*;\n    #[test]\n"
        "    fn t() {}\n}\n#[test]\n#[should_panic]\nfn lone() {}\n",
        1,
        9,
    ),
    "a.zig": (
        'const std = @import("std");\nfn add(a: i32, b: i32) i32 {\n    return a + b;\n}\n'
        'test "add" {\n    try std.testing.expect(add(1, 2) == 3);\n}\n',
        4,
        3,
    ),
    "a.ts": (
        "export function f() {\n  return 1;\n}\n"
        "describe('f', () => {\n  it('works', () => {});\n});\n"
        "test.skip('x', () => {});\n"
        "if (import.meta.vitest) {\n  const { it } = import.meta.vitest;\n}\n",
        3,
        7,
    ),
    "a.py": (
        'def f():\n    """Add.\n\n    >>> f()\n    1\n    """\n    return 1\n\n\n'
        "def test_f():\n    assert f() == 1\n\n\n"
        "class TestF:\n    def test_x(self):\n        pass\n\n\n"
        '@fixture\ndef testing_tool():\n    return 2\n\n\nif __name__ == "__main__":\n'
        "    import doctest\n\n    doctest.testmod()\n",
        7,
        10,
    ),
    "main.py": ('def main():\n    pass\n\n\nif __name__ == "__main__":\n    main()\n', 4, 0),
}


@pytest.mark.parametrize(
    ("path", "text", "meaning", "tests"), [(k, *v) for k, v in INLINE_TESTS.items()]
)
def test_inline_tests_are_found_from_the_tree(path, text, meaning, tests):
    count = budget.measure(blob(f"src/{path}", text))
    assert (count.meaning, count.tests) == (meaning, tests)


def test_budget_shows_inline_tests_in_their_own_column():
    rust, *_ = INLINE_TESTS["a.rs"]
    blobs = [blob("src/a.rs", rust), blob("tests/test_a.py", "x = 1\n")]
    rows = dict(budget.run(policy_with(), blobs).table)
    assert rows["rust"] == "1"
    assert rows["--- tests inline (uncounted)"] == "9"
    assert rows["--- tests by path (uncounted)"] == "1"


def stealth_repo(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "src.py").write_text("x = 1\n")
    blobs.git(tmp_path, "add", "src.py")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    assert cli.main(["hide", "--path", str(tmp_path)]) == 0
    return tmp_path


def test_stealth_puts_everything_under_the_git_directory(tmp_path):
    root = stealth_repo(tmp_path)
    hidden = root / ".git" / "harmos"
    assert (hidden / "harmos.toml").is_file()
    assert (hidden / "hooks" / "pre-commit").stat().st_mode & 0o111
    assert (hidden / "hooks" / "commit-msg").stat().st_mode & 0o111
    assert blobs.git(root, "config", "core.hooksPath").strip() == ".git/harmos/hooks"
    assert blobs.git(root, "status", "--short") == ""
    policy = load_policy(root)
    assert policy.stealth == hidden
    assert policy.guide == ".git/harmos/GUIDE.md"
    (hidden / "GUIDE.md").write_text("Read `src.py`.\n")
    collected = blobs.collect(root, policy, staged=False)
    assert ".git/harmos/GUIDE.md" in {b.path for b in collected}
    assert guide.run(policy, collected, staged=True).ok
    assert cli.main(["hide", "--path", str(tmp_path)]) == 0


def test_stealth_step_fails_on_any_trace_in_the_tree(tmp_path):
    root = stealth_repo(tmp_path)
    policy = load_policy(root)
    (root / ".git" / "harmos" / "GUIDE.md").write_text("Kept for harmos; read `src.py`.\n")
    (root / "src.py").write_text("x = 1  # harmos: allow clones because no\n")
    result = stealth.run(policy, blobs.collect(root, policy, staged=False))
    assert [(f.where, f.kind) for f in result.findings] == [("src.py:1", "trace")]
    (root / "src.py").write_text("x = 1\n")
    assert stealth.run(policy, blobs.collect(root, policy, staged=False)).ok


def test_stealth_refuses_a_tree_that_carries_the_policy(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text("[budget]\nlines = 20000\n")
    assert cli.main(["hide", "--path", str(tmp_path)]) == 1


def test_policy_allowances_cover_a_path_with_a_reason():
    pair = [blob("src/a.py", COPY_A), blob("src/b.py", COPY_B)]
    granted = {"check": "clones", "path": "src/b.py", "because": "surcharges will diverge"}
    assert clones.run(policy_with(clone_min_nodes=20, allow=[granted]), pair).ok
    bare = {"check": "clones", "path": "src/b.py"}
    assert "allowance" in kinds(clones.run(policy_with(clone_min_nodes=20, allow=[bare]), pair))
    spurious = [blob("src/a.py", SPURIOUS)]
    file_wide = {"check": "comments", "path": "src/a.py", "because": "a transcript kept verbatim"}
    assert comments.run(policy_with(max_comment_ratio=2.0, allow=[file_wide]), spurious).ok


def test_survey_reads_the_graph_and_weighs_the_dependencies():
    blobs = [
        blob("pyproject.toml", '[project]\nname = "x"\ndependencies = ["httpx>=0.27", "pyyaml"]\n'),
        blob("app/a.py", "from .b import f\nimport httpx\n"),
        blob("app/b.py", "from .a import g\n"),
        blob("app/c.py", "x = 1\n"),
        blob("app/main.py", "from .c import x\n"),
    ]
    result = survey.run(policy_with(), blobs)
    assert result.ok
    [cycle] = sections(result, "cycle")
    assert cycle.detail == "app/a.py <-> app/b.py"
    assert sections(result, "orphan") == []
    listed = reading_order(result)
    assert listed.index("app/c.py") < listed.index("app/main.py")
    assert {name: verdict for name, (verdict, _line) in dependencies(result).items()} == {
        "httpx": "one file",
        "pyyaml": "unmatched",
    }
    rows = dict(result.table)
    assert int(rows["budget.lines"]) >= int(rows["--- meaning"])
    assert "app/a.py <-> app/b.py" in render(result)


def sections(result, kind: str):
    return [f for f in result.findings if f.kind == kind]


def reading_order(result) -> list[str]:
    [listed] = sections(result, "order")
    return [line.strip("- `") for line in listed.detail.splitlines()]


def dependencies(result) -> dict[str, tuple[str, str]]:
    return {
        line.split("  ")[0]: (f.where, line)
        for f in sections(result, "dependency")
        for line in f.detail.splitlines()
    }


def gate_from_templates(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    hooks = tmp_path / ".git-hooks"
    hooks.mkdir()
    for name in ("pre-commit", "commit-msg"):
        (hooks / name).write_bytes(template(f"git-hooks/{name}"))
        (hooks / name).chmod(0o755)
    (tmp_path / "harmos.toml").write_bytes(template("harmos.toml"))
    blobs.git(tmp_path, "config", "core.hooksPath", ".git-hooks")
    return tmp_path


def steps_printed(out: str) -> list[str]:
    return re.findall(r"^\[(?:ok  |FAIL)\] ([a-z]+):", out, re.MULTILINE)


def test_the_gate_passes_on_a_project_built_from_the_templates(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    assert cli.main(["check", "--path", str(root)]) == 0
    analyses = [s for s in cli.STEPS if s not in EXTERNAL and s != "stealth"]
    assert steps_printed(capsys.readouterr().out) == analyses
    blobs.git(root, "add", "-A")
    assert cli.main(["check", "--path", str(root), "--staged"]) == 0


def test_the_policy_and_the_hook_are_exempt_from_the_guide_by_construction(tmp_path):
    root = gate_from_templates(tmp_path)
    policy = load_policy(root)
    collected = blobs.collect(root, policy, staged=False)
    assert {b.path for b in collected} == {
        "harmos.toml",
        ".git-hooks/pre-commit",
        ".git-hooks/commit-msg",
    }
    assert guide.counted(policy, collected) == []


def test_the_gate_asks_for_a_reading_order_once_a_counted_file_exists(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    (root / "app.py").write_text("def main():\n    return 0\n")
    assert cli.main(["check", "--path", str(root)]) == 1
    assert "GUIDE.md is missing" in capsys.readouterr().out
    (root / "GUIDE.md").write_text("Read `app.py`.\n")
    assert cli.main(["check", "--path", str(root)]) == 0


def test_a_failing_command_stops_the_gate_with_a_non_zero_exit(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    (root / "harmos.toml").write_text(
        "[commands]\n"
        f"format = ['{sys.executable} -c pass']\n"
        f"lint = ['{sys.executable} -c \"import sys; sys.exit(3)\"']\n"
        f"test = ['{sys.executable} -c pass']\n"
    )
    assert cli.main(["check", "--path", str(root)]) == 1
    out = capsys.readouterr().out
    assert steps_printed(out) == ["format", "lint"]
    assert "exit 3" in out


def test_the_index_is_measured_not_the_working_tree(tmp_path):
    root = gate_from_templates(tmp_path)
    (root / "app.py").write_text("x = 1\n")
    blobs.git(root, "add", "app.py")
    (root / "app.py").write_text("x = 2\n")
    policy = load_policy(root)
    staged = {b.path: b.data for b in blobs.collect(root, policy, staged=True)}
    tree = {b.path: b.data for b in blobs.collect(root, policy, staged=False)}
    assert staged == {"app.py": b"x = 1\n"}
    assert tree["app.py"] == b"x = 2\n"


RUST_DOCS = """//! Crate docs.
//!
//! Second paragraph.

/// Returns the fill for an order.
///
/// Splits the 9-digit sequence 4/3, the file
/// below `floor`.
/// The lightweight validators used to dial peers.
/// Loop until the order no longer hits the fill limit.
pub fn fill(order: u64, floor: u64) -> u64 { order + floor }

/// Returns the floor.
pub fn floor() -> u64 { 1 }

// ---- inputs ----
pub fn inputs() {}
// harmos: allow clones because the two grammars differ
pub fn parse() {}
"""


def test_doc_comments_are_judged_as_blocks_and_visited_once():
    parsed = blob("src/lib.rs", RUST_DOCS)
    result = comments.run(policy_with(max_comment_ratio=5.0), [parsed])
    assert [(f.where, f.kind) for f in result.findings] == [
        ("src/lib.rs:13", "obvious"),
        ("src/lib.rs:16", "label"),
    ]
    assert budget.measure(parsed).comments == 12
    assert [a.check for a in lang.allowances(parsed.tree, parsed.data)] == ["clones"]


def test_a_trailing_comment_does_not_join_the_line_below_it():
    text = "x = 1  # imports\n# we changed this from the old lookup to the new one\ny = 2\n"
    result = comments.run(policy_with(max_comment_ratio=5.0), [blob("src/a.py", text)])
    assert [(f.where, f.kind) for f in result.findings] == [
        ("src/a.py:1", "label"),
        ("src/a.py:2", "history"),
    ]


def test_amendments_reads_a_changed_file_that_is_not_utf8(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "blob.bin").write_bytes(b"\xff\xfe\x00 harmos: allow clones because x")
    assert amendments.run(policy_with(root=tmp_path), staged=False).ok


CARGO = """[package]
name = "{name}"
version.workspace = true
edition.workspace = true

[dependencies]
anyhow.workspace = true
serde = {{ workspace = true, features = ["derive"] }}
tokio.workspace = true
tracing.workspace = true
hex.workspace = true
"""


def test_manifest_shapes_are_exempt_from_the_clone_check_by_default():
    pair = [blob(f"crates/{n}/Cargo.toml", CARGO.format(name=n)) for n in ("alpha", "beta")]
    assert clones.run(policy_with(), pair).ok
    assert not clones.run(policy_with(clone_exempt=[]), pair).ok


def test_survey_matches_a_rust_crate_used_by_path_and_lists_it_once():
    blobs = [
        blob("crates/a/Cargo.toml", '[dependencies]\nmoneybot-config = { path = "../c" }\n'),
        blob("crates/b/Cargo.toml", '[dependencies]\nanyhow = "1"\nserde = "1"\n'),
        blob("crates/c/Cargo.toml", '[dependencies]\nanyhow = "1"\n'),
        blob("crates/a/src/main.rs", "fn main() { moneybot_config::data_path(); }\n"),
        blob("crates/b/src/lib.rs", '#[serde(rename = "x")]\nstruct S;\n'),
    ]
    rows = dependencies(survey.run(policy_with(), blobs))
    assert rows["moneybot-config"][0] == "one file"
    assert rows["serde"][0] == "one file"
    assert rows["anyhow"][1].endswith("declared in crates/b/Cargo.toml, crates/c/Cargo.toml")
    assert len(rows) == 3


def test_a_divider_is_punctuation_on_the_first_line_of_a_block():
    text = (
        "/// Layout of the blob tree.\n///\n/// `dir/NNNN/NNN/{seq}.bin`: the sequence split 4/3.\n"
        "pub fn layout() {}\n"
        "// ---- inputs ----\n// each new version the monitor sees is written here\n"
        "pub fn inputs() {}\n"
        "// the old version of the parser kept two passes\npub fn parse() {}\n"
    )
    result = comments.run(policy_with(max_comment_ratio=5.0), [blob("src/a.rs", text)])
    assert [(f.where, f.kind) for f in result.findings] == [
        ("src/a.rs:5", "label"),
        ("src/a.rs:8", "history"),
    ]


def test_data_is_read_but_not_parsed_counted_or_compared():
    policy = policy_with(data=["data"], must_resolve=["data/*"])
    twins = [blob(f"data/{n}.json", '{"rows": [1, 2, 3]}\n' * 30, policy) for n in ("a", "b")]
    note = blob("README.md", "See `data/a.json`.\n", policy)
    assert blobs.kind("tests/data/a.json", policy) is Kind.DATA
    assert twins[0].tree is None and twins[0].language == "json"
    rows = dict(budget.run(policy, [*twins, note]).table)
    assert rows["--- data (uncounted)"] == "60"
    assert rows["--- meaning"].startswith("1 /")
    assert clones.run(policy_with(clone_min_nodes=8, data=["data"]), twins).ok
    assert links.run(policy, [*twins, note]).ok
    assert dict(survey.run(policy, [*twins, note]).table)["--- data (uncounted)"] == "60"
    made = policy_with(generated=["gen"])
    shown = dict(budget.run(made, [blob("gen/x.py", "a = 1\n", made)]).table)
    assert shown["--- generated (uncounted)"] == "1"


def test_documentation_is_measured_by_characters_not_by_line_breaks():
    words = " ".join(["word"] * 35)
    narrow = blob("a.md", textwrap.fill(words, 40) + "\n")
    wide = blob("a.md", words + "\n")
    assert budget.measure(narrow).meaning == budget.measure(wide).meaning == 2
    items = (
        "- one\n- two\n  continued\n- three\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n"
        "```\nx = 1\ny = 2\n```\n\n# Title\n"
    )
    assert budget.measure(blob("b.md", items)).meaning == 3 + 3 + 2 + 1
    toml = blob("docs/x.toml", "a = 1\nb = 2\n")
    assert toml.kind is Kind.DOC and budget.measure(toml).meaning == 2


def test_a_command_is_a_value_with_a_condition_and_a_deadline(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text(
        "[commands]\ndeadline = 30\nformat = ['ruff format .']\n"
        "test = [{ run = 'cargo test', when = ['*.rs'], deadline = 900 }]\n"
    )
    policy = load_policy(tmp_path)
    assert policy.commands["format"] == [Command("ruff format .", (), 30)]
    assert policy.commands["test"] == [Command("cargo test", ("*.rs",), 900)]
    assert policy.commands["lint"] == []


def test_defaults_come_from_the_template_and_a_list_replaces_them(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_bytes(template("harmos.toml"))
    shipped = {k: v for k, v in vars(load_policy(tmp_path)).items() if k != "root"}
    assert shipped == {k: v for k, v in vars(Policy(root=tmp_path)).items() if k != "root"}
    assert blobs.kind("vendor/x.js", Policy(root=tmp_path)) is Kind.DATA
    assert blobs.kind("tools/uv.lock", Policy(root=tmp_path)) is Kind.DATA
    assert blobs.kind("tests/__snapshots__/a.snap", Policy(root=tmp_path)) is Kind.TEST
    (tmp_path / "harmos.toml").write_text('[paths]\nexclude = ["fixtures"]\n')
    policy = load_policy(tmp_path)
    assert policy.exclude == ["fixtures"]
    assert policy.tests == Policy(root=tmp_path).tests


def test_a_command_runs_only_when_a_measured_path_matches_its_condition(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    (root / "app.py").write_text("def main():\n    return 0\n")
    (root / "GUIDE.md").write_text("Read `app.py`.\n")
    text = "[commands]\ntest = [{ run = 'touch .git/ran', when = ['*.rs'] }]\n"
    (root / "harmos.toml").write_text(text)
    assert cli.main(["check", "--path", str(root)]) == 0
    assert "skipped" in capsys.readouterr().out
    assert not (root / ".git" / "ran").exists()
    (root / "lib.rs").write_text("fn main() {}\n")
    (root / "GUIDE.md").write_text("Read `app.py` and `lib.rs`.\n")
    assert cli.main(["check", "--path", str(root)]) == 0
    assert (root / ".git" / "ran").exists()


def test_a_command_that_exceeds_its_deadline_fails_the_step(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    sleep = f"{sys.executable} -c 'import time; time.sleep(5)'"
    (root / "harmos.toml").write_text(f'[commands]\nlint = [{{ run = "{sleep}", deadline = 1 }}]\n')
    assert cli.main(["check", "--path", str(root)]) == 1
    assert "exceeded its deadline of 1 s" in capsys.readouterr().out


def test_the_message_check_refuses_a_machine_in_the_history():
    policy = policy_with()
    assert message.run(policy, "Add the gate\n\nWhy it comes first.\n").ok
    assert message.run(policy, "Add the gate\n\nCo-Authored-By: Ana <ana@example.com>\n").ok
    assert message.run(policy, "Add the gate\n# a comment git drops\n").ok
    assert [f.kind for f in message.run(policy, "x" * 73 + "\n").findings] == ["subject"]
    assert not message.run(policy, "Add the gate\nbody without a blank line\n").ok
    machine = message.run(
        policy,
        "Add the gate\n\nCo-Authored-By: Claude <noreply@anthropic.com>\n"
        "\U0001f916 Generated with a tool\n",
    )
    assert [(f.where, f.kind) for f in machine.findings] == [
        ("line 3", "machine"),
        ("line 4", "machine"),
        ("line 4", "machine"),
    ]
    assert not message.run(policy_with(stealth=Path("/x")), "Set up harmos here\n").ok


def test_the_message_check_refuses_every_credit_and_passes_a_dependency():
    cfg = policy_with()
    for credit in (
        "Signed-off-by: Claude <noreply@anthropic.com>",
        "Assisted-by: Cursor",
        "Reviewed-by: renovate[bot]",
        "Reviewed by Claude.",
        "Claude wrote the tests.",
        "Drafted with ChatGPT, then edited.",
        "AI-generated scaffolding for the parser.",
    ):
        assert not message.run(cfg, f"Add the gate\n\n{credit}\n").ok, credit
    for plain in (
        "Add the Anthropic client behind the gateway.",
        "Move the cursor to the end of the line on paste.",
        "Co-Authored-By: Ana <ana@example.com>",
        "Reviewed-by: Ana <ana@example.com>",
    ):
        assert message.run(cfg, f"Add the gate\n\n{plain}\n").ok, plain


def test_the_message_check_lets_a_required_disclosure_trailer_name_the_tool():
    cfg = policy_with(disclosure=["Assisted-by"])
    assert message.run(cfg, "Add the gate\n\nassisted-by: Cursor\n").ok
    for credit in (
        "Co-Authored-By: Claude <noreply@anthropic.com>",
        "Drafted with ChatGPT, then edited.",
        "Claude wrote the tests.",
    ):
        assert not message.run(cfg, f"Add the gate\n\n{credit}\n").ok, credit


def test_the_message_command_reads_the_file_git_hands_it(tmp_path, capsys):
    root = gate_from_templates(tmp_path)
    note = root / ".git" / "COMMIT_EDITMSG"
    note.write_text("Add the gate\n\nCo-Authored-By: Claude <noreply@anthropic.com>\n")
    assert cli.main(["message", str(note), "--path", str(root)]) == 1
    assert "names a machine" in capsys.readouterr().out
    note.write_text("Add the gate\n")
    assert cli.main(["message", str(note), "--path", str(root)]) == 0


def test_a_message_allowance_covers_the_phrases_and_needs_a_reason():
    policy = policy_with()
    allowed = (
        "Forbid the generator boilerplate\n\n"
        "harmos: allow message because the commit names the phrases it forbids\n"
        'It adds "generated with" to the list.\n'
    )
    assert message.run(policy, allowed).ok
    bare = message.run(policy, "Forbid it\n\nharmos: allow message\nGenerated with care.\n")
    assert [f.kind for f in bare.findings] == ["allowance", "machine"]
    assert not message.run(policy_with(stealth=Path("/x")), allowed).ok


def test_links_resolve_section_references_and_source_ids():
    policy = policy_with(must_resolve=["rules/*.md"])
    blobs = [
        blob("PRINCIPLES.md", "# P\n\n## 1. One\n\n## 2. Two\n"),
        blob("docs/sources.toml", '[[source]]\nid = "kay-2012"\ntitle = "t"\nfile = "k.pdf"\n'),
        blob(
            "rules/a.md",
            "See `PRINCIPLES.md` §2 and `PRINCIPLES.md` §7, entry `kay-2012`.\n"
            "Also entries `nope-1999` and `kay-2012`, and `GONE.md` §1.\n",
        ),
    ]
    assert [f.what for f in links.run(policy, blobs).findings] == [
        "PRINCIPLES.md has no section 7",
        "GONE.md does not exist",
        "nope-1999 is not in docs/sources.toml",
    ]


def test_sources_report_an_entry_no_document_cites(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "sources.toml").write_text(
        '[[source]]\nid = "kay-2012"\ntitle = "t"\nfile = "k.pdf"\n'
        '[[source]]\nid = "lost-1970"\ntitle = "t"\nfile = "l.pdf"\n'
    )
    result = sources.run(policy_with(root=tmp_path), [blob("PRINCIPLES.md", "From `kay-2012`.\n")])
    assert [f.where for f in result.findings if f.kind == "uncited"] == ["lost-1970"]
    assert not result.ok
    both = blob("PRINCIPLES.md", "From `kay-2012` and `lost-1970`.\n")
    assert sources.run(policy_with(root=tmp_path), [both]).ok


def test_a_cap_limits_one_file_and_the_first_pattern_applies(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text('[caps]\n"rules/00-core.md" = 2\n"rules/*.md" = 10\n')
    policy = load_policy(tmp_path)
    assert policy.caps == [("rules/00-core.md", 2), ("rules/*.md", 10)]
    text = "one two\n\nthree four\n\nfive six\n"
    pair = [blob("rules/00-core.md", text, policy), blob("rules/10-commit.md", text, policy)]
    result = budget.run(policy, pair)
    assert not result.ok
    assert [(f.where, f.what) for f in result.findings] == [
        ("rules/00-core.md", "3 lines of meaning, cap 2")
    ]


def test_exposition_names_narration_and_honours_an_allowance():
    told = blob(
        "docs/a.md",
        "# A\n\nPreviously this used a regex; as discussed, the legacy path stays for now.\n",
    )
    assert [f.what for f in exposition.run(policy_with(), [told]).findings] == [
        "narrates: 'Previously'",
        "narrates: 'as discussed'",
        "narrates: 'legacy'",
        "narrates: 'for now'",
    ]
    calm = blob(
        "docs/b.md", "# B\n\nThe parser reads the tree now, and a new version ships weekly.\n"
    )
    assert exposition.run(policy_with(), [calm]).ok
    note = "<!-- harmos: allow exposition because the rule quotes the words -->\n"
    assert exposition.run(policy_with(), [blob("rules/x.md", note + 'No "previously".\n')]).ok
    bare = blob("rules/y.md", '<!-- harmos: allow exposition -->\nNo "previously".\n')
    assert [f.kind for f in exposition.run(policy_with(), [bare]).findings] == [
        "allowance",
        "narration",
    ]
    assert exposition.run(policy_with(), [blob("src/a.py", "# previously a regex\n")]).ok
    marked = blob("c.md", "<!-- generated: x -->\ntext\n<!-- /generated -->\n")
    assert budget.measure(marked).meaning == 1


def test_the_shipped_hooks_are_the_repository_hooks():
    root = Path(__file__).parents[2]
    for name in ("pre-commit", "commit-msg"):
        assert template(f"git-hooks/{name}") == (root / ".git-hooks" / name).read_bytes()


def test_where_refuses_an_install_outside_the_repository(monkeypatch):
    assert (cli.bundle() / "rules").is_dir()
    monkeypatch.setattr(cli, "__file__", "/opt/venv/lib/python3/site-packages/harmos/cli.py")
    with pytest.raises(SystemExit):
        cli.bundle()


def test_the_claude_code_installer_adds_each_permission_rule_once():
    import importlib.util

    path = Path(__file__).parents[2] / "adapters" / "claude-code" / "install.py"
    spec = importlib.util.spec_from_file_location("install", path)
    install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(install)
    held = {"allow": ["Bash(git commit *)"], "ask": ["Bash(git push *)"]}
    settings = {"model": "opus", "permissions": held}
    added = install.grant(settings)
    assert ("ask", "Bash(git commit *)") in added
    assert ("ask", "Bash(git push *)") not in added
    assert settings["model"] == "opus" and held["allow"] == ["Bash(git commit *)"]
    assert held["ask"][0] == "Bash(git push *)"
    assert install.grant(settings) == []


def test_rust_files_are_read_after_their_modules_paths_and_path_crates():
    policy = policy_with()
    blobs = [
        blob(
            "Cargo.toml",
            '[workspace]\n[workspace.dependencies]\nx = { path = "crates/x" }\n',
            policy,
        ),
        blob("crates/x/Cargo.toml", '[package]\nname = "x"\n', policy),
        blob(
            "crates/x/src/lib.rs",
            "pub mod a;\npub mod unused;\nuse crate::a::b::go;\npub fn run() { a::f(); go() }\n",
            policy,
        ),
        blob("crates/x/src/a.rs", "pub mod b;\npub fn f() {}\n", policy),
        blob("crates/x/src/a/b.rs", "use super::f;\npub fn go() { f() }\n", policy),
        blob("crates/x/src/unused.rs", "pub fn u() {}\n", policy),
        blob(
            "crates/y/Cargo.toml",
            '[package]\nname = "y"\n[dependencies]\nx.workspace = true\n',
            policy,
        ),
        blob("crates/y/src/main.rs", "fn main() { x::run() }\n", policy),
        blob(
            "crates/z/Cargo.toml",
            '[package]\nname = "z"\n[dependencies]\nx = { path = "../x" }\n',
            policy,
        ),
        blob("crates/z/src/lib.rs", "pub fn z() {}\n", policy),
    ]
    present = {b.path for b in blobs}
    crates = guide.crate_edges(blobs)

    def after(path):
        return guide.read_after(next(b for b in blobs if b.path == path), present, crates)

    assert after("crates/x/src/lib.rs") == {"crates/x/src/a.rs", "crates/x/src/a/b.rs"}
    assert after("crates/x/src/a.rs") == set()
    assert after("crates/x/src/a/b.rs") == {"crates/x/src/a.rs"}
    assert after("crates/y/src/main.rs") == {"crates/x/src/lib.rs"}
    assert after("crates/z/src/lib.rs") == {"crates/x/src/lib.rs"}
    result = survey.run(policy, blobs)
    order = reading_order(result)
    assert order.index("crates/x/src/a.rs") < order.index("crates/x/src/a/b.rs")
    assert order.index("crates/x/src/a/b.rs") < order.index("crates/x/src/lib.rs")
    assert order.index("crates/x/src/lib.rs") < order.index("crates/y/src/main.rs")
    assert sections(result, "cycle") == []


def test_the_reading_order_runs_in_the_declared_direction(tmp_path):
    code = [blob("src/a.py", "from .b import x\n"), blob("src/b.py", "x = 1\n")]
    descent = blob("GUIDE.md", "Read `src/a.py` then `src/b.py`.\n")
    ascent = blob("GUIDE.md", "Read `src/b.py` then `src/a.py`.\n")
    assert not guide.run(policy_with(), [descent, *code]).ok
    assert guide.run(policy_with(), [ascent, *code]).ok
    down = policy_with(guide_order="dependents-first")
    assert guide.run(down, [descent, *code]).ok
    assert "out-of-order" in kinds(guide.run(down, [ascent, *code]))
    free = policy_with(guide_order="any")
    assert guide.run(free, [descent, *code]).ok and guide.run(free, [ascent, *code]).ok
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text('[guide]\norder = "sideways"\n')
    with pytest.raises(ValueError):
        load_policy(tmp_path)


def test_naming_a_file_in_passing_is_not_reading_it():
    code = [blob("src/a.py", "from .b import x\n"), blob("src/b.py", "x = 1\n")]
    told = blob(
        "GUIDE.md",
        "The composition is `src/a.py`, read last.\n\n`src/b.py` is the value.\n\n"
        "`src/a.py` composes it.\n",
    )
    assert guide.run(policy_with(), [told, *code]).ok
    aside = blob("GUIDE.md", "Start with `src/b.py`; a caller is `src/a.py`.\n")
    result = guide.run(policy_with(), [aside, *code])
    assert result.ok and dict(result.table)["covered"] == "2 / 2"


def test_amendments_show_each_threshold_that_differs_from_the_template(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text(
        "[budget]\nlines = 20000\n[clones]\nsimilarity = 0.92\nexempt = ['Makefile']\n"
        "[guide]\norder = 'any'\n[paths]\nexclude = ['fixtures', 'dist']\n"
        "[commands]\nformat = ['ruff format .']\n"
    )
    result = amendments.run(load_policy(tmp_path), staged=False)
    assert result.ok
    assert [(f.where, f.what) for f in result.findings if f.kind == "drift"] == [
        ("harmos.toml:clones.exempt", "adds Makefile beyond the template"),
        ("harmos.toml:clones.similarity", "0.92 here, 0.85 in the template"),
        ("harmos.toml:guide.order", "any here, dependencies-first in the template"),
        ("harmos.toml:paths.exclude", "adds fixtures beyond the template"),
    ]
    assert "4 value(s) differ from the template" in result.headline


def test_amendments_name_a_file_that_lands_outside_the_count(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "harmos.toml").write_text("[paths]\ngenerated = ['gen']\n")
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "old.js").write_text("var a = 1;\n")
    blobs.git(tmp_path, "add", "-A")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    for path, text in {
        "vendor/lib.js": "var b = 2;\n",
        "vendor/old.js": "var a = 3;\n",
        "gen/x.py": "x = 1\n",
        "src/a.py": "y = 2\n",
        "tests/test_a.py": "z = 3\n",
    }.items():
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).write_text(text)
    blobs.git(tmp_path, "add", "vendor", "gen", "src")
    policy = load_policy(tmp_path)
    staged = amendments.run(policy, staged=True)
    assert staged.ok
    assert [(f.where, f.what) for f in staged.findings if f.kind == "uncounted"] == [
        ("gen/x.py", "lands outside the count under paths.generated"),
        ("vendor/lib.js", "lands outside the count under paths.data"),
    ]
    assert "2 file(s) land outside the count" in staged.headline
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "bundle.js").write_text("var c = 4;\n")
    unstaged = amendments.run(policy, staged=False)
    assert ("dist/bundle.js", "lands outside the count under paths.exclude") in [
        (f.where, f.what) for f in unstaged.findings
    ]


def test_the_comment_ratio_counts_docstrings():
    rows = dict(comments.run(policy_with(), [blob("src/a.py", DOCSTRINGS)]).table)
    assert rows["comment lines"] == "4"
    assert rows["ratio"].startswith("0.400")


def described_repo(tmp_path):
    blobs.git(tmp_path, "init", "-q")
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("# It\n\nA thing in the terminal.\n")
    (tmp_path / "docs" / "DESIGN.md").write_text(
        "# Design\n\n## 1. What it is for\n\nPlay.\n\n## 2. Concepts\n\n"
        "| word | one line |\n|---|---|\n| board | seven stacks |\n\n## 3. Layers\n"
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "it"\n[project.scripts]\nit = "it:main"\n'
    )
    blobs.git(tmp_path, "add", "-A")
    blobs.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
    return tmp_path


def test_a_landed_concept_or_script_obliges_a_readme_touch(tmp_path):
    root = described_repo(tmp_path)
    policy = policy_with(root=root)
    assert description.run(policy, [], staged=True).ok

    design = root / "docs" / "DESIGN.md"
    rows = "| board | seven stacks |\n| level | search depth |"
    design.write_text(design.read_text().replace("| board | seven stacks |", rows))
    (root / "pyproject.toml").write_text(
        '[project]\nname = "it"\n[project.scripts]\nit = "it:main"\nit-gui = "it:gui"\n'
    )
    blobs.git(root, "add", "-A")
    stale = description.run(policy, [], staged=True)
    assert [f.where for f in stale.findings] == ["README.md"]
    assert "concept(s) level" in stale.findings[0].what
    assert "console script(s) it-gui" in stale.findings[0].what
    assert description.run(policy, [], staged=False).ok
    (root / "README.md").write_text("# It\n\nA thing with levels.\n")
    blobs.git(root, "add", "-A")
    assert description.run(policy, [], staged=True).ok


def test_a_deleted_manifest_declares_no_scripts():
    assert description.scripts("x/package.json", "") == set()
    assert description.scripts("x/pyproject.toml", "") == set()
    assert description.scripts("x/Cargo.toml", "") == set()
    assert description.scripts("x/package.json", '{"name": "x", "bin": {"x": "cli.js"}}') == {"x"}


def test_vocabulary_names_one_word_bound_to_two_kinds_of_thing():
    policy = policy_with()
    code = [
        blob(
            "src/plate.py",
            "FRAME = 20\nFACE = (1, 2, 3, 4)\nLIMIT = 10\n\n\ndef run():\n    pass\n",
            policy,
        ),
        blob(
            "src/window.py",
            'FRAME = "#2b3752"\nFACE = 2\nLIMIT = size()\ndrop = 3\n\n\ndef run():\n    pass\n',
            policy,
        ),
        blob("src/game.py", "def drop(column):\n    return column\n", policy),
        blob("src/other.ts", "const FRAME = 'two';\n", policy),
    ]
    result = vocabulary.run(policy, code)
    assert [f.where for f in result.findings] == ["FACE", "FRAME", "drop"]
    assert (
        "value of integer at src/plate.py:1; value of string at src/window.py:1"
        in result.findings[1].what
    )
    forgiven = "# harmos: allow vocabulary because the window's frame is a colour\n"
    code[1] = blob("src/window.py", forgiven + code[1].data.decode(), policy)
    assert vocabulary.run(policy, code).ok


def test_dead_names_a_definition_nothing_in_the_code_reaches():
    policy = policy_with(dead_roots=["plugin"])
    code = [
        blob(
            "pyproject.toml",
            '[project]\nname = "x"\n[project.scripts]\nx = "x.app:serve"\n',
            policy,
        ),
        blob("x/app.py", "from .game import drop\n\n\ndef serve():\n    drop(1)\n", policy),
        blob(
            "x/game.py",
            "__all__ = ['exported']\nLEVELS = range(1, 6)\n\n\ndef outcome():\n    pass\n\n\n"
            "def drop(column):\n    return column\n\n\ndef exported():\n    pass\n\n\n"
            "def plugin():\n    pass\n\n\ndef helper():\n    pass\n",
            policy,
        ),
        blob(
            "tests/test_game.py",
            "from x.game import helper\n\n\ndef test_h():\n    helper()\n",
            policy,
        ),
    ]
    result = dead.run(policy, code)
    assert [f.where for f in result.findings] == ["x/game.py:2", "x/game.py:5", "x/game.py:21"]
    assert "value LEVELS" in result.findings[0].what
    assert "function_definition outcome" in result.findings[1].what
    assert "function_definition helper" in result.findings[2].what
    forgiven = "# harmos: allow dead because the registry reaches it by name\n"
    code[2] = blob("x/game.py", forgiven + code[2].data.decode(), policy)
    assert dead.run(policy, code).ok


def test_the_design_marks_each_field_essential_or_derived():
    good = (
        "# D\n\n## 2. Concepts\n\n| word | one line |\n|---|---|\n| board | stacks |\n\n"
        "### board\n\n| field | essential or derived |\n|---|---|\n| columns | essential |\n"
        "| side to move | derived: the parity of the disc count |\n\n## 3. Layers\n"
    )
    assert description.fields(good) == []
    assert description.concepts(good) == {"board"}
    bad = good.replace("| field | essential or derived |", "| field | note |")
    assert [f.kind for f in description.fields(bad)] == ["fields"]
    vague = good.replace("| columns | essential |", "| columns | sometimes |")
    assert "neither" in description.fields(vague)[0].what
    stray = good.replace("### board", "### level")
    assert "no row in the concept table" in description.fields(stray)[0].what
    assert not description.run(policy_with(), [blob("docs/DESIGN.md", vague)], staged=False).ok


def test_the_survey_hints_at_pure_functions_inside_a_layer():
    gui = blob(
        "app/gui.py",
        "import tkinter as tk\nfrom tkinter import Canvas\n\n\ndef fall(y):\n    return y + 1\n\n\n"
        "def shade(c):\n    return c\n\n\n"
        "class Window:\n    def __init__(self):\n        tk.Tk()\n\n\n"
        "def draw():\n    return Canvas()\n\n\ndef centre(x):\n    return x\n",
    )
    [hint] = sections(survey.run(policy_with(survey_layers=["tkinter"]), [gui]), "layer")
    assert (hint.where, hint.what, hint.detail) == (
        "app/gui.py",
        "names tkinter; 3 of 5 definitions never do",
        "fall, shade, centre",
    )


def test_dead_sees_a_macro_used_inside_another_macro_and_under_an_ifdef():
    policy = policy_with()
    code = [
        blob(
            "x/cpu.c",
            "#define MASK0 (1 | 2)\n#define MASK (MASK0 | 4)\n"
            "#define DUP2(F, n) F(n) F(n + 1)\n#define DUP4(F, n) DUP2(F, n) DUP2(F, n + 2)\n"
            "#ifdef TRACE\n#define LOG 1\n#else\n#define LOG 0\n#endif\n"
            "int main(void) { return MASK + LOG; }\n",
            policy,
        ),
    ]
    result = dead.run(policy, code)
    assert [f.where for f in result.findings] == ["x/cpu.c:3", "x/cpu.c:4"]
    assert "DUP2" in result.findings[0].what


CFG_TEST = (
    "pub fn checksum(b: &[u8]) -> u16 { b.len() as u16 }\n\n"
    "#[cfg(test)]\nmod tests {\n    use super::*;\n    #[test]\n"
    '    fn sums() { assert_eq!(checksum(b"ab"), 2); }\n}\n'
)


def test_a_cfg_test_module_is_an_inline_test():
    tree = blob("x/lib.rs", CFG_TEST).tree
    spans = lang.inline_tests(tree, "rust")
    assert any(first <= CFG_TEST.index("mod tests") < last for first, last in spans)


def test_dead_does_not_name_an_inline_test_module_and_does_not_count_its_reads():
    policy = policy_with()
    code = [
        blob(
            "x/lib.rs",
            "pub fn checksum(b: &[u8]) -> u16 { b.len() as u16 }\n\n"
            "fn only_tests_use_me() {}\n\n"
            "#[cfg(test)]\nmod tests {\n    use super::*;\n"
            "    #[test]\n    fn sums() { only_tests_use_me(); "
            'assert_eq!(checksum(b"ab"), 2); }\n}\n',
            policy,
        ),
        blob("x/main.rs", 'mod lib;\nfn main() { lib::checksum(b""); }\n', policy),
    ]
    result = dead.run(policy, code)
    assert [f.where for f in result.findings] == ["x/lib.rs:3"]
    assert "only_tests_use_me" in result.findings[0].what


CONDITIONAL = (
    "#define F_SIZE 32\n"
    "#if F_SIZE == 32\n"
    "static int width = 4;\n"
    "#elif F_SIZE == 64\n"
    "static int width = 8;\n"
    "#endif\n"
    "int main(void) { return width; }\n"
)


def test_an_if_condition_is_not_a_binding():
    found = [(b.name, b.kind) for b in lang.bindings(blob("x/a.c", CONDITIONAL).tree)]
    assert ("F_SIZE", "preproc_def") in found
    assert [k for _, k in found if k == "binary_expression"] == []
    assert [n for n, _ in found].count("F_SIZE") == 1


C_SOURCE = (
    "int width = 4;\n"
    "int helper(int);\n"
    "int helper(int x) { return x; }\n"
    "typedef unsigned int u32;\n"
    "struct point { int x; };\n"
    "static int lonely(int);\n"
    "static int lonely(int y) { return y; }\n"
    "int main(void) { return width + helper(1); }\n"
)


def test_c_declarations_are_bindings_and_a_prototype_is_its_function():
    found = [(b.name, b.kind) for b in lang.bindings(blob("x/a.c", C_SOURCE).tree)]
    assert found == [
        ("width", "value"),
        ("helper", "function_definition"),
        ("helper", "function_definition"),
        ("u32", "type_definition"),
        ("point", "type_definition"),
        ("lonely", "function_definition"),
        ("lonely", "function_definition"),
        ("main", "function_definition"),
    ]
    cfg = policy_with()
    result = dead.run(cfg, [blob("x/a.c", C_SOURCE, cfg)])
    assert [f.where for f in result.findings] == ["x/a.c:4", "x/a.c:5", "x/a.c:6"]
    assert "lonely" in result.findings[2].what
    header = blob("x/a.h", "int helper(int);\n", cfg)
    assert vocabulary.run(cfg, [header, blob("x/a.c", C_SOURCE, cfg)]).ok


def test_a_struct_tag_and_its_typedef_are_one_name():
    cfg = policy_with()
    code = [blob("x/dev.h", "typedef struct Dev Dev;\nstruct Dev {\n    int n;\n};\n", cfg)]
    assert vocabulary.run(cfg, code).ok
    assert [b.kind for b in lang.bindings(code[0].tree)] == ["type_definition", "type_definition"]
    assert len(dead.run(cfg, code).findings) == 1


def test_a_reason_outweighs_an_ambiguous_verb_but_not_narration():
    assert (
        comments.classify("# updated in place because the protocol wants one writer", "x", "python")
        is None
    )
    assert (
        comments.classify("# moved to the end so that the index is written last", "x", "python")
        is None
    )
    assert comments.classify("# moved to the end", "x", "python") == "history"
    assert (
        comments.classify("# we moved it because the index must be last", "x", "python")
        == "history"
    )


def test_a_binary_or_oversized_file_is_data_the_budget_names():
    cfg = policy_with()
    binary = blob("assets/logo.png", "\x89PNG\x00\x00rest", cfg)
    huge = blob("src/table.py", "x = 1\n" * 400_000, cfg)
    assert binary.kind is Kind.DATA and binary.tree is None
    assert huge.kind is Kind.DATA and huge.tree is None
    rows = dict(budget.run(cfg, [binary, huge, blob("src/a.py", "y = 2\n", cfg)]).table)
    assert rows["--- meaning"].startswith("1 /")
    assert rows["--- data by size or bytes (uncounted)"].startswith("2 file(s): ")
    declared = policy_with(data=["assets"])
    rows = dict(budget.run(declared, [blob("assets/logo.png", "\x00", declared)]).table)
    assert "--- data by size or bytes (uncounted)" not in rows


def test_vocabulary_accepts_a_macro_tested_by_an_if():
    policy = policy_with()
    assert vocabulary.run(policy, [blob("x/a.c", CONDITIONAL, policy)]).ok
