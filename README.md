# harmos

A rulebook for coding agents and a commit gate that enforces it, imported into every
project so that the way a system gets built does not depend on who or what is building
it. The rules and skills are markdown that Claude Code, or any agent that reads
instructions, loads at the start of a session. The gate is two git hooks running
`harmos`: they refuse a commit that goes over the line budget, duplicates structure,
leaves a definition nothing reaches, comments what the code already says, narrates
history in the documentation, or credits a tool in its message. It binds a person at
the keyboard exactly as it binds an agent.

```
[FAIL] comments: 1 spurious, ratio 0.012
         orders.py:22 (obvious)  increment the total
[FAIL] clones: 1 same shape, 0 similar shape, 0 repeated prose
         2 copies, 48 nodes (same shape function_definition)  orders.py:11-18, orders.py:1-8
           | first instance:
           |   def invoice_total(invoice):
           |       amount = 0
           |       for item in invoice.items:
[FAIL] dead: 1 definition(s) nothing reaches
         orders.py:21 (dead)  function_definition legacy_total is defined and nothing in the code reaches it
```

Eight sources that disagree about mechanism and agree about the goal: a system you can
hold whole is a system you can change. `PRINCIPLES.md` is the argument; everything
else is the enforcement.

| source | contributes |
|---|---|
| Kay and VPRI's STEPS reports | lines of meaning, removable optimizations, the description as source |
| Popek and Goldberg 1974 | the three conditions a layer must satisfy, and the condition for stacking |
| Van Roy 2006, with Felleisen | the four-layer ordering, and the test for when a concept is justified |
| Armstrong 2003 | the error kernel, let it crash, supervision, no defensive code |
| Simon 1962 | near-decomposability, and why the residual coupling is where the surprises live |
| Meadows 2008 | where the leverage is, and why every measure gets gamed |
| Lamport 1978, Fischer, Lynch and Paterson 1985, Waldo 1994, Shapiro 2011 | the assumptions the network forces, and what converges without coordination |
| Moseley and Marks 2006, Codd 1970, Hickey 2013, Helland 2015, Kreps 2013, Elm, and the interface masters | the log of facts, the views derived from it, and the screen as one of them |

## What is agent-specific, and what is not

```
rules/      plain markdown. 00-core.md is one page and always on; the rest on demand
skills/     one directory per skill, each a SKILL.md with YAML frontmatter
tools/      the checks. A CLI called harmos, with --json
bin/harmos    a shim, so the CLI works without installing anything
tools/harmos/templates/  the two hooks and the policy a project copies, shipped in the package
docs/       DESIGN.md, the bundle's own description, and sources.toml, the cited material by hash
adapters/   the only part that knows about a particular agent
```

Nothing in `rules/`, `skills/` or `tools/` names an agent. `adapters/` is the import
page, in the sense of `rules/40-virtualization.md`: one short list of everything the
bundle needs from the outside world. Porting to a new agent means writing one adapter,
not touching the bundle.

## Install the tools once

The checks are an ordinary command-line program. Put it on `PATH` and every skill,
from any bundle, and every agent can call it without knowing where this repository is:

```sh
uv tool install --editable ./tools
harmos where     # prints the bundle root
harmos check     # the gate
```

Editable, so editing this repository changes behaviour immediately, and `harmos where`
refuses any other install, since the rules and the skills live only here. If you would
rather install nothing, `./bin/harmos` does the same thing through `uv run`.

## Install for Claude Code

```sh
./adapters/claude-code/install.py              # prints a plan, changes nothing
./adapters/claude-code/install.py --apply
```

One symlink per skill and one for the rules:

| link | effect |
|---|---|
| `~/.claude/skills/harmos-<skill>` -> `skills/harmos-<skill>` | skills become `/harmos-bootstrap`, `/harmos-shrink`, ... |
| `~/.claude/rules/harmos-core.md` -> `rules/00-core.md` | one page of rules, every session |

A rule about an action rather than a file's content is out of the gate's sight, so the
installer also adds permission rules to `~/.claude/settings.json`. A commit, a push, a
tag, a pull request, a release and a publish are `ask`, so Claude Code stops for your
approval before each, auto mode included; `--no-verify` is `deny`. A rule matches the
command as written: it catches an agent's drift, and `sh -c` gets past it. The installer
only adds rules, and `--no-permissions` leaves the file alone.

### Using two bundles at once

Claude Code names a skill after its directory entry under `~/.claude/skills/` and does
not look inside subdirectories, so a bundle cannot claim a namespace by nesting. The
prefix therefore lives in each skill's own name. Two bundles with different prefixes:

```sh
./adapters/claude-code/install.py --apply
ln -s /path/to/other-bundle/skills/work-bootstrap ~/.claude/skills/work-bootstrap
```

give `/harmos-bootstrap` and `/work-bootstrap` with no collision, both live-editable
through the symlink. A bare name collides by accident, and which one wins is filesystem
read order. A prefixed name collides only when two bundles pick the same prefix, which
is a choice you can see.

The installer refuses to replace anything already present.

Two further notes on composing bundles:

- **Keep the always-on part to one page each.** Two bundles loading ten rule files
  apiece would fill the context between them and contradict each other where they
  overlap. That is why `rules/00-core.md` exists and the rest are read on
  demand. Pass `--all-rules` to load everything.
- **Rules cannot ship inside a plugin.** They have to be a file under
  `~/.claude/rules/` or an `@` import in a `CLAUDE.md`, which is what the installer
  does.

For a project-scoped install instead of a global one, put `@<bundle>/rules/00-core.md`
in the project's `CLAUDE.md`, with the path `harmos where` prints.

## Install for another agent

```sh
./adapters/generic/build.py --skills --out /path/to/project/AGENTS.md
./adapters/generic/build.py --core  --out /path/to/project/AGENTS.md
```

The whole contract for a new agent is three facts:

1. Read `rules/00-core.md` at session start. One page.
2. Skills are `skills/*/SKILL.md`, markdown with YAML frontmatter holding `name` and
   `description`. Load a body when its description matches the task.
3. Tools are the `harmos` command, with `--json` for machine output and a non-zero exit
   when a check fails.

If an agent reads a single instructions file, use `build.py`. If it has a skills
directory, point it at `skills/`. If it has neither, the rules are still readable
markdown.

## Use in a project

```sh
mkdir -p .git-hooks
cp "$(harmos where)/tools/harmos/templates/git-hooks/"* .git-hooks/
chmod +x .git-hooks/*
cp "$(harmos where)/tools/harmos/templates/harmos.toml" .
git config core.hooksPath .git-hooks
```

The hooks call `harmos` from `PATH`, so a project needs the install above;
`./bin/harmos` runs the checks by hand and does not reach the hooks. The first commit
needs a `GUIDE.md` naming each source file in the order to read it, since the guide
step fails without one; the `harmos-bootstrap` skill writes it with the rest of the
gate.

Fill in `[commands]` in `harmos.toml` with the project's formatter, linter and tests.
A fresh clone needs `git config core.hooksPath .git-hooks` again, because the setting
is per-clone; say so in the project's README. In every path list a bare name matches
at any depth, a leading slash anchors it to the root, and `*` and `?` are wildcards.
The template's four path lists are the whole of what is excluded, counted as tests,
read as documentation or shown as data; a list set in the policy replaces the
template's, so nothing outside the count is hidden in the tool.
The policy file and the hook are exempt from the guide by construction, since the
amendments step lists them instead.

Or let the agent do it: invoke `bootstrap` right after the stack is chosen.

## Stealth

For a tree that must not carry the policy, the hook or the guide:

    harmos hide

Everything then lives under the git directory, which git never tracks and `git clean`
never touches: `.git/harmos/harmos.toml`, both hooks under `.git/harmos/hooks/`, and beside
them `GUIDE.md` and `DESIGN.md`. `core.hooksPath` points at the hidden
hook. The tools find the policy there whenever the root has none, read the hidden
documents into every check, and run one extra step, `stealth`, that fails if any file
in the tree contains the word harmos.

Three things change. The guide's co-change check does not run, since the guide is in
no diff. The policy is local and unlisted by the amendments step, so nobody but you
governs it. And an allowance cannot be a comment, so it is an entry in the hidden
policy:

    [[allow]]
    check = "clones"
    path = "src/parser.py"
    lines = "10-80"
    because = "the two grammars will diverge"

A fresh clone has none of this. Stealth is per machine, by construction.

## Adopting an existing system

    harmos survey

prints what the checks measure and three things they do not: lines by directory, the
import graph for Python, TypeScript and Rust with its cycles, orphans and
most-depended-on files and a reading order derived from it, each declared dependency
once, with the manifests that declare it and the files that use it, and, for each
library the policy lists under `survey.layers`, the share of a module's definitions that
never name it. It ends with the baseline the policy should start from, so that the gate
passes on the untouched system and only ratchets down. It prints in the shape of every
other check, each section a finding with its members as detail, and `--json` gives the
same to a machine. The `harmos-adopt` skill turns that into a dated plan.

## The checks

`harmos check` runs these steps in order. A failing formatter, linter or test stops
the run; the analyses after them all run and report together. Every analysis reads the
source as written: a name that a preprocessor, a macro, a code generator or reflection
produces exists only after a build or at run time and is invisible to it, and a
definition reached that way carries an allowance.

| step | what it does |
|---|---|
| `format` | runs the formatters; fails if a staged file differs from the index afterwards, so you re-stage, and names any other file the formatter rewrote |
| `lint` | runs the linters |
| `test` | runs the tests |
| `stealth` | in stealth only: fails if any file in the tree names the tool |
| `generate` | compares every generated region with what its sources produce |
| `links` | checks that every path written in prose, under the declared patterns, exists, that a section reference such as `PRINCIPLES.md` §2 names a heading, and that a cited entry is in `docs/sources.toml` |
| `sources` | verifies each fetched source against its hash, and fails on an entry in `docs/sources.toml` that no document cites |
| `guide` | checks that `GUIDE.md` covers every counted file, in the direction `guide.order` declares against the Python, TypeScript and Rust imports, and changes when files do |
| `description` | when a console script or a concept row in the design lands, the same commit touches the README; every field table in the design marks each field essential or derived |
| `exposition` | names narration in documentation, the phrases of rule 15 that have no other reading |
| `comments` | counts comments and names each spurious one by category |
| `clones` | finds duplicated structure and repeated prose, and prints the shared shape |
| `vocabulary` | names a module-level name bound in two files to different kinds of thing, or to literals of different kinds |
| `dead` | names a module-level definition that nothing in the code reaches; a test reaching it does not count, an inline test is neither read nor a reader, a macro's body counts as a use, and `dead.roots` names what the outside reaches; reach is by bare name across files, so a name defined twice stays alive while either is used |
| `budget` | counts lines of meaning against 20,000 |
| `amendments` | lists changes to the rules, the hooks, any value in `harmos.toml`, every allowance added, every new file that lands outside the count, and each threshold or uncounting entry that differs from the installed template, so the ratifier sees them; never fails |

A command is a string, or a table with `run`, `when` and `deadline`:

```toml
[commands]
deadline = 600
test = [
  { run = "cargo nextest run --workspace", when = ["*.rs", "Cargo.toml", "Cargo.lock"] },
  "uv run pytest -q",
]
```

`when` is a list of path patterns in the policy's pattern language: the command runs when
a measured file, staged or in the working tree, matches one, and a bare string runs
always. `deadline` is seconds, the table's value is the default for every command, and a
command may set its own. The output names each command that was skipped and why.

Each runs alone: `harmos clones`, `harmos budget`, `harmos comments`. Add `--staged` to
measure the git index, which is what the commit will contain, and `--json` for
machine output. `harmos policy` prints the resolved policy.

**The reading order** runs dependencies first by default, so a reader meets nothing
before what it is built from. A module's opening statement defines it before its code is
read, so the descent from the entry point is a definition before use too: `guide.order`
in the policy may be `dependents-first` for that, or `any` for the author's own order
with coverage and co-change still checked. Either choice is an amendment the gate lists.

**The commit message** is checked by the second hook, `commit-msg`, which runs
`harmos message` on the file git hands it: one subject under `message.max_subject`
characters, a blank line before the body, and nothing matching `message.forbidden`,
which by default is any trailer or phrase crediting a model or tool, "generated
with", a session link and a marker emoji, while a dependency named as a dependency
passes; the policy extends the list. A message that must name a phrase,
because it changes the list or the rule, carries `harmos: allow message because
<reason>` in its body on the user's say-so, which covers the phrase patterns and nothing
else. A project whose own policy requires disclosing the tools behind a change lists
the trailer it requires under `message.disclosure`, `["Assisted-by"]` for one: a line
that is that trailer may name the tool, and every other line is held to the list. In
stealth the message may not name the tool either. The gate cannot see the message,
which is why this is a second hook.

**Lines of meaning** are non-blank, non-comment lines, measured from the syntax tree so
a comment is a comment in every language. Prose has no syntax tree and no formatter, so
a line of it is 88 characters of a paragraph, rounded up, with a list item, a table row
or a heading counting at least one; where the author pressed return does not change the
count. Tests, generated code and data are shown and do not consume the budget;
documentation is inside it. Data is what nobody here wrote by hand, measurements,
fixtures, lock files and vendored code, declared under `paths.data`: it is read, so a
link into it resolves and its size is shown, and nothing looks inside it. A file over
2 MB or holding a NUL byte is data whatever the policy says, and the budget table names
it. A test is a file the policy's patterns name,
or test code found from the tree wherever it sits: a Rust `#[cfg(test)]` module or
`#[test]` function, a Zig `test` block, a `describe`, `it` or `test` call or an
`import.meta.vitest` block in TypeScript, and in Python a `test_` function, a `Test`
class, a doctest, or a `__main__` block that calls a test runner. The two are shown as
separate columns. Optimizations have their own column, because the system must run with
them off. A Python docstring is meaning, since it is the contract of what it opens; the
comment audit reads it, and the comment ratio counts it, since it is prose beside code
either way.

**A cap** is a limit on one file. `[caps]` in the policy maps a path pattern to lines of
meaning, the first matching pattern applies, and the budget step fails on a file over its
cap. The core rule page carries one, because "one page" is a number or it is a wish.

**Clones** are found by hashing structure with identifiers, literals and operators
normalized away, so a renamed copy still matches. Near-identical definitions are caught by
comparing node-type trigrams, and runs of three or more identical lines across
documentation files are reported too. A manifest, `Cargo.toml`, `package.json` or
`pyproject.toml`, has the shape its build tool fixes, so its shape is exempt by default
and `clones.exempt` in the policy extends the list; its lines still count. Every group
prints the shared shape and an excerpt, because the point is to make the missing concept
visible, not to report a number. A copy that is coincidental is allowed at its site with a comment,
`harmos: allow clones because <reason>`, which covers the next definition or the whole
file; one without a reason fails, and the gate lists every new one at commit time.

**Spurious comments** are classified `history`, `commented-out-code`,
`restates-code`, `label`, `obvious`, or `todo-without-reference`. Pragmas, licences,
and comments that give a reason are kept. A run of line comments on consecutive lines
that share a marker is one comment, so a doc block is judged as the text it is.

**Narration** in documentation is the same failure in prose, and the `exposition` step
names it: the phrases of rule 15 that have no other reading. The words that are also
ordinary English, a plain "now" or "new", are left to review. A document that quotes the
phrases carries `harmos: allow exposition because <reason>` in an HTML comment, which
the prose measure does not count.

One tree-sitter grammar pack serves every check that reads structure, across about 45 languages,
including Move and Solidity, so adding a language is a one-line change in
`tools/harmos/lang.py`.

Thresholds live in `harmos.toml`. Changing one is an amendment and belongs in a commit
that says why; see `rules/05-constitution.md`.

## The rules

<!-- generated: rules -->
| file | in one line |
|---|---|
| `00-core.md` | the non-negotiables, one page, always on |
| `05-constitution.md` | who may change which rules, and what ratifies it |
| `10-commit.md` | commit early, never without asking, never broken, no machine in the history |
| `15-exposition.md` | artifacts are standalone exposition; the order of discovery belongs in history |
| `20-bootstrap.md` | the gate goes in before the code |
| `25-guide.md` | every system has documentation and a GUIDE.md stating what to read in what order |
| `30-budget.md` | 20,000 lines of meaning, no duplication, almost no comments |
| `35-generated.md` | anything repeated is generated from one source, and the generator is idempotent |
| `40-virtualization.md` | the three conditions a layer must satisfy |
| `45-layer-order.md` | reach for the weakest layer; add a concept only when the fix would be nonlocal |
| `50-late-binding.md` | name the concepts, design the notation last, the description is the source |
| `55-growing.md` | a concept is defined at its first appearance, in terms already given, and is then first-class |
| `60-supervision.md` | error kernel, let it crash, supervise, no defensive code |
| `65-distribution.md` | state the assumptions the network forces, order by happened-before, coordinate only what is exclusive |
| `67-log-and-view.md` | keep the facts immutable and in order, derive every view from them, and make a user action a fact |
| `68-operations.md` | one command runs it, its events are facts, every call has a deadline, an alert closes on a person |
| `70-feedback.md` | put feedback where the decision is made, and assume every measure will be gamed |
| `80-working.md` | scope, verification, irreversible actions, toolchain, writing |
<!-- /generated -->

## The skills

<!-- generated: skills -->
| skill | when |
|---|---|
| `harmos-adopt` | an existing system, built without the gate |
| `harmos-bootstrap` | right after the stack is chosen |
| `harmos-describe` | writing or fixing docs/DESIGN.md |
| `harmos-failure-review` | before shipping, or after an incident |
| `harmos-layer-check` | before adding any abstraction |
| `harmos-leverage-review` | a problem keeps coming back |
| `harmos-propose-commit` | a unit of work is done |
| `harmos-shrink` | clones reported, or over budget |
<!-- /generated -->

## Development

Once per clone, because the setting is not versioned:

```sh
git config core.hooksPath .git-hooks
```

Then `harmos check`, from any directory in the clone. The formatter, linter and tests
are the `[commands]` in `harmos.toml`, and `harmos format`, `harmos lint` and
`harmos test` run each step alone.

The bundle is subject to its own rules. `harmos check` runs over this repository
exactly as it runs over any project, and the generated regions in this
file are produced by the spec in `harmos.toml`.

## License

Apache License 2.0. See `LICENSE`.
