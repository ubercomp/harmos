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
| rule | one page under `rules/` stating a constraint and its reasoning, citing works listed by URL and hash in `docs/sources.toml`; the core page is always on, the rest are read on demand |
| skill | a procedure an agent runs when its situation arises, one `SKILL.md` with frontmatter |
| adapter | the one part that knows about a particular agent, under `adapters/` |
| policy | a project's `harmos.toml`: thresholds, caps on single files, which paths count as what, the commands to run and the allowances; its defaults are the template shipped in the package, and it lives under the git directory when the tree must not carry it, which is stealth |
| blob | a file as the checks see it: path, bytes, kind and syntax tree, read once from the working tree or the index; the kind is code, test, doc, generated, optimization or data, decided from the policy, or data for a file over 2 MB or holding a NUL byte, with test lines inside a code file found from the tree and data read but not parsed |
| check | a pure function from the policy and the blobs, with the staged diff or the path listing from git where a check needs them, to a result; the survey is the check that measures without judging |
| command | a declared formatter, linter or test runner: a shell line, the path patterns a measured file must match for it to run, and the seconds it may take |
| gate | the two hooks: `harmos check` running the steps in order on the index at pre-commit, and `harmos message` on the message git hands it at commit-msg; a step is a check or a command |
| result | what a step returns: whether it passed, a headline, its purpose, what to do, and its findings, each a place, a statement and a kind of failure |
| guide | `GUIDE.md`: every counted file named, in the direction the policy declares against the Python, TypeScript and Rust imports, dependencies first unless it says otherwise; the policy file and the hooks are exempt by construction, and other languages are parsed but not graphed |
| design | `docs/DESIGN.md`, this document: the description the system is built from, its concepts, layers, error kernel and budget |
| allowance | `harmos: allow <check> because <reason>` at a site, exempting the next definition or the whole file from that check; an `[[allow]]` entry in the policy when the tree must not name the tool, or a line in a commit message for the message check; written only on the user's instruction, listed by the gate |
| amendment | a change to a governed path: a rule, a hook, or a value in the policy |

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

### result

| field | essential or derived |
|---|---|
| name | essential |
| purpose | essential |
| findings | essential |
| table | essential |
| advice | essential |
| ok | derived: no finding, and every measure under its limit |
| headline | derived: one sentence from ok and the count |

## 3. Layers

| part | layer | why not weaker |
|---|---|---|
| every check in `tools/harmos/` | 1, pure functions over a list of blobs | |
| `tools/harmos/result.py`, rendering | 1 | |
| `tools/harmos/message.py` | 1, over the message text | |
| `tools/harmos/policy.py` | 1, after one read of the policy file | |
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
