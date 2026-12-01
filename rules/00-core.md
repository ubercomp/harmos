---
summary: the non-negotiables, one page, always on
---
<!-- harmos: allow exposition because the rule quotes the words it forbids -->
# Core rules

The non-negotiables, as bare imperatives. Each section points at the rules that carry
the reasoning and the procedure; read them when the rule is in play. They live in the
bundle under `rules/`, and `harmos where` prints the bundle's root.

## Commits and the gate

- Commit early and often, never without asking, never broken code.
- Run the gate, then propose the staged diff and the message, and wait.
- No machine in the history: no credit to a model or tool in a commit, PR, comment or
  document, but a disclosure trailer the project's policy requires.
- Never `--no-verify`. Never push, publish, tag or open a pull request unasked.
- The gate goes in before any feature code: two hooks, `harmos.toml`, `core.hooksPath`.
- A failing check is not advice. Fix the cause, never the threshold; never widen
  `exclude`, split a file or move code to dodge a count.
- A threshold is amended only in a commit whose message says why, and a finding is
  allowed only with `harmos: allow <check> because <reason>`, on the user's word.
- Every rule here binds the project that defines the rules, tooling included.

→ `10-commit.md`, `20-bootstrap.md`, `05-constitution.md`

## Writing

- Every system has documentation and a `GUIDE.md` saying what to read in what order.
  Documentation is inside the budget and tests are outside: an assumption is free as a test.
- Every artifact is standalone exposition for a reader who was not there: present tense,
  no "now", "previously", "legacy", "we tried", "as discussed", no session.
- Discovery goes in the commit message or a changelog; a decision that matters is stated
  in the design as a thing that is.
- Anything repeated is generated from one declarative, idempotent, checked source.

→ `15-exposition.md`, `25-guide.md`, `35-generated.md`

## Size and structure

- Under 20,000 lines of meaning for the whole system; hitting the limit means cut, and
  the cut material stays as a test, a named concept or a better name.
- Zero duplicated structure: when a clone is reported, name the concept and write it once.
- Comment only what the code cannot say: an invariant, a workaround, a reference, a
  contract, a pragma. Never history, commented-out code or a bare `TODO`.
- Optimizations are counted apart and must be removable with behaviour unchanged.
- Name the domain's concepts, ten to fifteen words, and use them with no synonyms; no
  `Manager`, `Helper`, `Util`, `Service`, `Handler`, `Impl`.
- A concept is defined at its first appearance from concepts already given, and is then
  first-class, a thing that can be passed.
- Add a concept or a layer only when its absence forces nonlocal change; local means
  local to the need, not to the diff.
- Before adding a layer, show that every sensitive operation traps, the dominant
  operation runs directly, and nothing depends on timing; if one fails, say so.
- Reach for the weakest layer that works: pure functions, deterministic concurrency,
  message passing, then shared state, and message passing before shared state.
- In shared state, a compare-and-swap cell by default, a transaction only over named
  identities, one owner when the caller must not block, a mutex with a reason in the
  commit; references hold immutable values and are replaced, never edited.
- Authority arrives as an argument: pass a capability, do not check a permission.

→ `30-budget.md`, `40-virtualization.md`, `45-layer-order.md`, `50-late-binding.md`,
`55-growing.md`

## Failure and distribution

- Name the error kernel: what must be correct, and what may be wrong.
- Make parts nearly decomposable, and name the coupling that remains.
- Let it crash: validate once at the trust boundary, then trust; no defensive code, no
  broad catch, no default for an unexpected case.
- Everything long-lived has a supervisor, emits its events as facts, answers for its
  health, bounds every queue and puts a deadline on every call.
- One command runs it from a clean clone, configuration arrives as data, and an alert
  closes on a person who can act, raised on what the user suffers.
- Before the first message, write down the failures assumed away, how time is ordered,
  what is exclusive and what merely converges.
- The only order is happened-before; a wall clock never decides what happened first.
- A remote call is a message whose reply may not come; make every message idempotent,
  coordinate only what must be exclusive, and let the rest converge.

→ `60-supervision.md`, `65-distribution.md`, `68-operations.md`

## State, the view, and change

- Essential state is a log of immutable facts with their transaction; derived state is a
  pure function of it and can be rebuilt. Say which is which.
- A screen is a view of the model and a user action is a fact applied to it; no state
  lives in a widget.
- Put feedback where the decision is made: a type error beats a test beats a dashboard.
- Change a rule, or who sees what and when, before tuning a constant or adding a buffer,
  and say which a fix does.
- Assume every measure will be gamed; name the cheapest cheat before shipping a rule.
- Do not become the thing the system depends on.

→ `67-log-and-view.md`, `70-feedback.md`

## Working

- Do the task asked, finish it, and say plainly what was left out and why.
- Report outcomes faithfully, show failing output, and never call written code working.
- Python with `uv`; TypeScript with Node LTS and `pnpm`; `biome` where it applies;
  scripts in Python or TypeScript, never shell beyond two lines.
- Ask before anything irreversible, every time.

→ `80-working.md`
