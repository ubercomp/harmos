# Reading order

What to read to understand this bundle, in the order that makes each part follow from
the one before. Nothing here is read before something it depends on, which `harmos
guide` enforces against the import graph.

About four hours for the whole thing. The principles and the rules are the first two,
the code and its tests the second two.

## 1. What it is for

`README.md` says what the bundle is and how it installs. Read the first two sections
and stop; the rest is reference you will come back to.

`PRINCIPLES.md` is the argument. Eight sources, what each contributes, and where they
meet. It is the only long document here and the only one written to be read once
rather than consulted. Everything else is derived from it.

`docs/DESIGN.md` is the description the bundle is built from: its concepts, the layer
each part lives in, what must be correct, and the budget. Read it before changing
anything.

## 2. The rules, in force order

`rules/00-core.md` is the page loaded into every session. Read it whole. If you read
nothing else you will still behave correctly most of the time.

`rules/05-constitution.md` next, because it says who may change the rest and what
ratifies a change. It outranks every other rule.

Then the rest, in the order they are numbered:

- `rules/10-commit.md`, the commit loop and what may not appear in history
- `rules/15-exposition.md`, artifacts as standalone exposition
- `rules/20-bootstrap.md`, the gate before the code
- `rules/25-guide.md`, documentation and this file
- `rules/30-budget.md`, lines of meaning, duplication, comments
- `rules/35-generated.md`, repetition is generated
- `rules/40-virtualization.md`, when a layer is sound
- `rules/45-layer-order.md`, which layer to reach for, and when a concept is needed
- `rules/50-late-binding.md`, vocabulary and the description as source
- `rules/55-growing.md`, how a concept enters the system
- `rules/60-supervision.md`, the error kernel and letting it crash
- `rules/65-distribution.md`, what the network forces you to assume
- `rules/67-log-and-view.md`, the log of facts and the views derived from it
- `rules/68-operations.md`, running it, watching it, and changing it while it runs
- `rules/70-feedback.md`, where to intervene
- `rules/80-working.md`, the operational agreements

## 3. The procedures

`skills/` holds one directory per procedure, each a single `SKILL.md`. Read
`skills/harmos-bootstrap/SKILL.md` and `skills/harmos-propose-commit/SKILL.md`, which
are the two that run most often. The other six are read when their situation arises
and are listed in `README.md`.

## 4. The checks

Read these in order. Each one uses only what came before it.

`tools/harmos/result.py` first. One `Result` per check, one `Finding` per thing found.
Every check returns this shape and nothing else, so the renderer is written once.

`tools/harmos/lang.py` is the only place that knows anything language-specific. Path to
grammar, which nodes are comments, which are definitions, which spans are tests. Adding
a language is a one-line change here.

`tools/harmos/blobs.py` is the file set. Each file is a `Blob` carrying its path, its
bytes, its kind, and its syntax tree, read either from the working tree or from the
git index. The index is what a pre-commit check must measure, because that is the
commit being made. A file is classified and parsed once here, and everything
downstream consumes a list of `Blob` without touching the filesystem or a parser.

`tools/harmos/config.py` is the project's policy, loaded from `harmos.toml`, or from
under the git directory in stealth, and the allowances a check honours, from the policy
and from the site. Defaults are the template, parsed once, and a list the policy sets
replaces the template's.

Then the twelve analyses. Each reads only the files above it; `comments` reads the measure
in `budget` and the narration phrases in `exposition`, and `description` reads the
staged diff the way `guide` does:

- `tools/harmos/budget.py`, lines of meaning per language against the limit, and each
  capped file against its cap
- `tools/harmos/exposition.py`, narration in documentation that a reader who was not
  there cannot follow
- `tools/harmos/comments.py`, how many comments and which say nothing
- `tools/harmos/clones.py`, duplicated structure and the shape it shares
- `tools/harmos/vocabulary.py`, a name bound at module level to two kinds of thing
- `tools/harmos/dead.py`, a module-level definition nothing in the code reaches
- `tools/harmos/generate.py`, regions derived from one source
- `tools/harmos/links.py`, paths, section references and source ids written in prose
  that must resolve
- `tools/harmos/guide.py`, this file's coverage, its order in the declared direction
  against the Python, TypeScript and Rust imports that point back into the repository, and, on the index, whether
  a commit that adds or removes a file touches it
- `tools/harmos/description.py`, on the index, that a commit which lands a console
  script, a concept or a decision record touches the README
- `tools/harmos/amendments.py`, changes to the rules, the hooks and the policy file,
  and the policy's distance from the template, listed for whoever commits
- `tools/harmos/stealth.py`, that the tree names nothing when the policy is hidden

`tools/harmos/message.py` runs at commit-msg time rather than pre-commit, on the message
file instead of the blobs: the subject's length, a blank line before the body, and
nothing that names a tool.

`tools/harmos/survey.py` measures a system before it is under the rules: lines by
directory, the import graph and a reading order from it, and dependencies by their
import sites. It reads the checks above and is read by nothing but the CLI.

`tools/harmos/commands.py` runs the declared formatter, linter and tests: each a command
with a condition on the measured paths and a deadline, declared in `harmos.toml` rather
than known here.

`tools/harmos/sources.py` fetches and verifies the reference material in
`docs/sources.toml`, and names the entries no document cites.

`tools/harmos/cli.py` last. It is the composition: which steps run, in what order, and
how a failure becomes an exit code. Read it after the parts it wires together.

## 5. The seams

`.git-hooks/pre-commit` is two lines and calls `harmos check --staged`;
`.git-hooks/commit-msg` is two lines and calls `harmos message` on the file git hands
it. Those four lines are the whole mechanism by which the rules bind. In stealth the
same hooks live under `.git/harmos/hooks/`, which `harmos hide` writes. `bin/harmos`
is the same call one level down, a shim that runs the checks through `uv` for anyone who
has not installed them, and `tools/pyproject.toml` declares the two dependencies and the
single console script that puts `harmos` on the path.

`adapters/claude-code/install.py` and `adapters/generic/build.py` are the only files
that know about a particular agent. Read one of them to see how a new agent would be
supported.

`tools/harmos/templates/` is what a new project copies, shipped inside the package so
that `harmos hide` writes it from any install: `tools/harmos/templates/harmos.toml`,
the policy with every threshold and path list at its default, and the two hooks,
`tools/harmos/templates/git-hooks/pre-commit` and
`tools/harmos/templates/git-hooks/commit-msg`, which a test holds byte-identical to this
repository's own.

## 6. Verifying what you just read

`tools/tests/test_checks.py` is the executable half of this document. Where the prose
above says what a check does, a test there says it in a form that fails when it stops
being true. Every step in the gate has at least one test there, as do the blob, its
kind, the import reader, the index reader, and the command itself: the step order, the
exit code, and the gate on a project built from the templates with nothing in it. Read
it against section 4, and prefer it where the two disagree.
