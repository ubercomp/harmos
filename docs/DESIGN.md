# Design

The description this bundle is built from. `GUIDE.md` says what to read in what order;
this says what the parts are, which layer each lives in, what must be correct, and how
much of the budget is spent.

## 1. What it is for

A project built through an agent accretes. Each context window sees a part, writes a
fresh copy rather than editing a shared one, and the system grows past what anyone
can hold. The bundle is for whoever wants the way a system gets built not to depend
on who or what is building it: rules an agent reads, procedures it runs, and checks
that run at commit time and decide before the commit is made. The user ratifies by
committing.

Out of scope: continuous integration, review tooling, editor integration, and any
check that needs to run the project. The gate measures text and syntax trees, runs the
project's own formatter, linter and tests through commands the project declares, and
knows nothing else about the project. Out of scope too is any judgement of whether
prose is true; the checks settle what a machine can settle and say so.

## 2. Concepts

| word | one line |
|---|---|
| rule | one page under `rules/` stating a constraint and its reasoning; the core page is always on, the rest are read on demand |
| skill | a procedure an agent runs when its situation arises, one `SKILL.md` with frontmatter |
| adapter | the one part that knows about a particular agent, under `adapters/` |
| policy | a project's `harmos.toml`: thresholds, caps on single files, which paths count as what, and the commands to run |
| blob | a file as the checks see it: path, bytes, kind and syntax tree, read once from the working tree or the index |
| kind | what a blob is for the checks: code, test, doc, generated, optimization or data, decided once from the policy; test lines inside a code file are found from the tree, and data is read but not parsed |
| check | a function from the policy and an input to a result: budget, comments, clones, exposition, vocabulary, dead, generate, links, stealth and guide take the blobs; guide on the index, description and amendments read the staged diff from git |
| gate | `harmos check`: the steps in order, run by the pre-commit hook on the index; a step is a check or one of the declared commands for format, lint and test |
| commit message | what the commit-msg hook hands to `harmos message` after the gate has run: one subject under the limit, a blank line, a body, and nothing that names a tool |
| command | a declared formatter, linter or test runner: a shell line, the path patterns a measured file must match for it to run, and the seconds it may take |
| result | what a step returns: whether it passed, a headline, its findings, its purpose and what to do |
| finding | one thing a step found: where, what, and which kind of failure |
| shape | a subtree with identifiers, literals and operators removed; what the clone check hashes and compares |
| generated region | a stretch of a file derived from other files by a spec in the policy, marked so nobody edits it by hand |
| reading order | `GUIDE.md`: every counted file named, in the direction the policy declares against the Python, TypeScript and Rust imports, dependencies first unless it says otherwise; the policy file and the hook are exempt by construction, and other languages are parsed but not graphed |
| amendment | a change to a governed path: a rule, the hook, or a value in the policy |
| allowance | a comment at a site, `harmos: allow <check> because <reason>`, exempting the next definition or the whole file from that check, an `[[allow]]` entry in the policy when the tree must not name the tool, or a line in a commit message for the message check; added only on the user's instruction, listed by the gate |
| stealth | the artifacts under the git directory instead of the tree, for a tree that must not carry them, put there by `harmos hide`; the policy is then local, and the tree is checked for any trace of the tool |
| survey | the measurements of a system before it is under the rules: lines by directory, the Python, TypeScript and Rust import graph with its cycles and orphans, each dependency once with the manifests that declare it and the files that use it, and a reading order to start the guide from |
| source | a cited work in `docs/sources.toml`, by URL and hash, fetched into `docs/sources/` and never committed; `harmos sources` verifies each and names the ones no document cites |
| template | what a new project copies, shipped inside the package: the policy at its defaults and the two hooks |
| manifest | a build tool's dependency file, `Cargo.toml`, `package.json` or `pyproject.toml`; its declarations feed the survey, and its shape is exempt from the clone check because the build tool fixes it |

### blob

| field | essential or derived |
|---|---|
| path | essential |
| data | essential |
| kind | derived: the path against the policy's patterns |
| language | derived: the path's extension or name |
| tree | derived: the data parsed by the language's grammar |

### command

| field | essential or derived |
|---|---|
| run | essential |
| when | essential |
| deadline | essential: the policy's default when the command sets none |

## 3. Layers

| part | layer | why not weaker |
|---|---|---|
| every check in `tools/harmos/` | 1, pure functions over a list of blobs | |
| `tools/harmos/result.py`, rendering | 1 | |
| `tools/harmos/message.py` | 1, over the message text | |
| `tools/harmos/config.py` | 1, after one read of the policy file | |
| `tools/harmos/blobs.py` | reads git and the filesystem at the boundary, then 1 | the files have to come from somewhere; git is asked once and the answer is a value |
| `tools/harmos/amendments.py`, with `tools/harmos/description.py` and `tools/harmos/guide.py` on the index | reads git, then 1 | the staged diff is the input |
| `tools/harmos/commands.py`, the format step | 4, the working tree is shared mutable state | a formatter rewrites files; the step measures what it left against the index |
| `tools/harmos/generate.py` with `--write`, `tools/harmos/sources.py` with `--fetch` | writes at the boundary, only on an explicit flag | the gate itself never writes |
| `tools/harmos/cli.py` | composition and exit code | |

There is no concurrency. Each run is one process that reads, computes and prints.

## 4. Error kernel

What must be correct is small: that the index is what gets measured when `--staged` is
passed, that every declared command whose condition holds runs in the declared order,
that a failed step produces a non-zero exit, and that the generator is a fixed point.
Each is tested: the index reader against a working tree that differs from it, the step
order, a skipped command, a deadline and the exit code through the command on a project
built from the templates, and the fixed point by generating twice. The hook is two
lines, so there is nothing between git and the gate to be wrong.

What is allowed to be wrong is every heuristic: the comment classifier's regular
expressions, the clone similarity, the guide's substring coverage, the reference
pattern. A false positive costs one iteration and has a recorded escape hatch in the
policy. A false negative is left to review, and the rules say so.

| failure | who notices | what happens |
|---|---|---|
| a check raises | git, because the hook exits non-zero | the commit does not happen; the next run starts clean |
| a language in the table has no grammar | the first parse of such a file raises | fix the table; nothing is silently counted as other |
| a declared command fails | the commands step, which stops at the first failure | the analyses after it do not run, so the output ends at the cause |
| a command exceeds its deadline | the commands step, which stops it | the step fails and names the deadline |
| a generate spec is wrong | the generate step reports it as a finding | the gate fails with the spec named |

Nothing is long-lived, so there is nothing to supervise. The person running the gate
is the supervisor, and every run is a restart from a known state.

## 5. Budget

The limit is 20,000 lines of meaning for the bundle, documentation included, and
`harmos budget` prints the count. The core rule page carries its own cap in the policy,
since it is the one file every session loads. About a third is spent, and nearly half
of that is documentation, which is the right proportion for a bundle whose product is
rules.

Outside the count, each by a list in the policy:

- `tools/tests/`, the tests, which are the oracle and not the system.
- `uv.lock`, shown as data; caches and virtual environments, excluded.
- `docs/sources/`, the cited material, which is fetched and not committed.

The one optimization is the parser cache in `tools/harmos/lang.py`, a single decorator
that can be removed with the result unchanged.
