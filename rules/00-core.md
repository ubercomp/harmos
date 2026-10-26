---
summary: the non-negotiables, one page, always on
---
<!-- harmos: allow exposition because the rule quotes the words it forbids -->
# Core rules

The non-negotiables, as bare imperatives. Each points at the file carrying the
reasoning and the procedure; read that file when the rule is in play. This is the only
rule file loaded every session, so it stays under a page.

## Commits

- Commit early and often. Never commit without asking. Never commit broken code.
- Run the gate before proposing a commit. Propose the staged diff and the message, wait.
- **No machine appears in the history.** No `Co-Authored-By` naming a model or tool,
  no "generated with", no model name, no session link, no marker emoji, anywhere in a
  commit, a trailer, a pull request, a comment, or documentation.
- Never `--no-verify`. Never push, publish, tag, or open a pull request unasked.

→ `10-commit.md`

## The rules bind their author

- Every rule here applies to the project that defines the rules. Run the gate on the
  tooling as well as the product, and hold neither to a weaker standard.

→ `05-constitution.md`

## Writing

- Every system has documentation and a `GUIDE.md` saying what to read in what order.
  Documentation is inside the budget and tests are outside, so an assumption is free as
  a test.
- Every artifact is standalone exposition, written as if read at one moment by a
  reader who was not present. The logic of teaching, not the logic of discovery.
- No "now", "previously", "legacy", "we tried", "as discussed", no reference to a
  session or a prior attempt. Present tense of a thing that simply is.
- Discovery goes in the commit message or a changelog. Nowhere else. A decision that
  matters is stated in the design as a thing that is, without the journey.
- Anything repeated is generated from one source, never retyped. The generator is
  declarative, idempotent, and checked before the commit. Cross-references are checked
  too.

→ `15-exposition.md`, `25-guide.md`, `35-generated.md`

## The gate

- The commit gate goes in before any feature code: `.git-hooks/` with its two hooks,
  `harmos.toml`, `core.hooksPath` set.
- A failing check is not advice. Fix the cause, never the threshold. Never widen
  `exclude`, split files, or move code to dodge a count.
- A threshold may be amended, in a commit whose message says why.
- A finding is allowed at its site with `harmos: allow <check> because <reason>`,
  written only when the user says so, with the user's reason.

→ `20-bootstrap.md`, `05-constitution.md`

## Size

- Under 20,000 lines of meaning for the whole system, all languages together. The
  limit is a pruning regime, not austerity: hitting it means cut, and cutting is how
  the system stays vigorous.
- The cut material stays, transformed: prose becomes a test, a duplicate a named
  concept, a comment a better name. Tests are outside the budget so the cut can land.
- Zero duplicated structure. When a clone is reported, name the shared concept and
  write it once.
- Do not comment, except for what the code cannot say: an invariant, a workaround and
  what breaks without it, a specification reference, an interface contract, a pragma.
- Never narrate history in a comment. Never leave commented-out code or a bare `TODO`.
- Optimizations are counted separately and must be removable with the behaviour
  unchanged.

→ `30-budget.md`

## Structure

- Name the concepts the domain has, ten to fifteen words, and use those words with no
  synonyms. No `Manager`, `Helper`, `Util`, `Service`, `Handler`, `Impl`.
- A concept is defined at its first appearance, in terms of concepts already given,
  and every later appearance is use. Once defined it is first-class: a thing that can
  be passed, not a convention or a documented string.
- Add a concept, abstraction, or layer only when its absence forces **nonlocal**
  changes. If the edit is local, you do not need it. Local means local to the need,
  not to the diff.
- Before adding a layer, show that every sensitive operation traps, that the dominant
  operation runs directly, and that nothing depends on timing. If one fails, say so.
- Reach for the weakest layer that works: pure functions, then deterministic
  concurrency, then message passing, then shared mutable state. Message passing is the
  default for concurrency, not shared state.
- Within shared state, classify by coordination before picking a mechanism: a
  compare-and-swap cell by default, a transaction only when you can name the
  identities that must move together, one serializing owner when the caller must not
  block. A mutex needs a reason in the commit. References hold immutable values and
  are changed by replacement, never edited in place.
- Authority arrives as an argument. Pass a capability rather than checking a
  permission.

→ `40-virtualization.md`, `45-layer-order.md`, `50-late-binding.md`, `55-growing.md`

## Failure

- Name the error kernel: what must be correct, and what is allowed to be wrong.
- Parts should be nearly decomposable: strong interaction inside a part, weak and rare
  between parts. The residual coupling is where the surprises live, so name it.
- Let it crash. Validate once at the trust boundary, then trust inside it. Do not
  program defensively, do not catch broadly, do not return a default for an unexpected
  case.
- Everything long-lived has a supervisor that notices it died and restarts it.
- One command runs it from a clean clone, and configuration arrives as data.
- A long-lived process emits its events as facts and answers for its health. Every
  queue is bounded and every call has a deadline.
- An alert closes on a person who can act, raised on what the user suffers.

→ `60-supervision.md`, `68-operations.md`

## Distribution

- Before the first message, write down which failures are assumed away, how time is
  ordered, what is exclusive, and what merely converges.
- The only order is happened-before. A wall clock never decides what happened first.
- A remote call is a message whose reply may not come; make every message idempotent.
- Coordinate only what must be exclusive. Let the rest converge.

→ `65-distribution.md`

## State and the view

- Essential state is a log of immutable facts with their transaction. Derived state
  is a pure function of the log and can be rebuilt; say which is which.
- A screen is a view of the model, and a user action is a fact applied to it. No
  state lives in a widget.

→ `67-log-and-view.md`

## Change

- Put feedback where the decision is made. A type error beats a test failure beats a
  dashboard.
- Prefer changing a rule, or who sees what and when, over tuning a constant or adding
  a buffer to absorb the problem. Say which a fix does.
- Assume every measure will be gamed. Before shipping a rule, name the cheapest way to
  satisfy it without doing the work.
- Do not become the thing the system depends on.

→ `70-feedback.md`

## Working

- Do the task asked. Finish it. Say plainly what was left out and why.
- Report outcomes faithfully. If tests fail, show the output. Never call something
  working on the strength of having written it.
- Python uses `uv`. TypeScript uses Node LTS with `pnpm`. Format with `biome` where it
  applies. Scripts are Python or TypeScript, never shell beyond two lines.
- Ask before anything irreversible, every time.

→ `80-working.md`
