---
summary: error kernel, let it crash, supervise, no defensive code
---
# Let it crash, but supervise

Source: Armstrong 2003. See `PRINCIPLES.md` §3.

## Identify the error kernel first

The first act of design is deciding which part must be correct and which part is
allowed to be wrong. Write it down in `docs/DESIGN.md`. The kernel is small, it is
defended with tests and types and review, and everything outside it may fail without
endangering the whole.

Correctness effort is a budget like lines are a budget. Spreading it evenly spends it
all and defends nothing.

## Hierarchy of tasks

Organise the work so the top-level task is full service and each lower task is
simpler and offers less. Try the top task. On failure do not repair in place: abandon
the attempt and try the simpler one. Simpler tasks are performed by simpler code, so
the chance of success rises as ambition falls.

As service degrades, the goal shifts from serving to protecting the system and
recording precisely why it failed. The error log is the thing that must survive the
crash.

## Let it crash

- An exception means the runtime did not know what to do. An error means the
  *programmer* did not know what to do. In the second case there is no sensible code
  to write, so write none and let the process die.
- Handle the failure somewhere else: a supervisor, a parent task, a retry at the
  boundary. Not in the function that failed.
- Crash at the point of detection with enough context to diagnose it later. If the
  built-in failure does not carry enough information, add information, not recovery.
- Restart from a known state rather than resuming from a damaged one. A restart that
  is not clean is not a restart.

## Measured, not argued

Gray measured Tandem systems built to survive faults. The software faults that reached
production were mostly transient, failing under one timing and passing under the next.
A restart from a known state cured what a retry in place could not, because the retry
re-ran the damaged state. Fail fast, keep a second copy with the state, restart from it.

## Do not program defensively

Validate once, at the boundary where data enters a trust domain, then trust it inside
that domain. A function given arguments outside its contract should crash. A trust
boundary is wherever a caller's word stops being good, a parser, a deserializer, an
endpoint acting for someone else, and across it nothing is taken on that word:
authority arrives as a capability under `rules/45-layer-order.md`, and a sensitive
operation traps where it is defined under `rules/40-virtualization.md`.

- Delete input checks that re-verify, inside one trust domain, what a caller upstream
  already guaranteed.
- Delete `catch` blocks that log and continue with a degraded value. That converts a
  loud failure into a silent wrong answer, which is strictly worse.
- Never return a default to paper over an unexpected case. If the specification does
  not say what to do, raise.
- Never catch a broad exception type around a block you did not write specifically to
  fail.

Separate error-handling code from normal-case code. A function that reads as the
happy path with failure handled elsewhere is a function you can check against the
specification.

## Supervise

Workers do the job and carry the bugs. Supervisors know only how to start, stop and
restart. Keep them separate: supervisor logic is generic and reusable, worker logic
is specific, and mixing them makes both untestable.

Every long-lived process has something above it that will notice it died and knows
how to bring it back. A process with no supervisor is a single point of failure
regardless of how carefully it was written. If a restart loop would thrash, bound it
and escalate to the simpler task, which is the hierarchy doing its job.

## Intentional naming

The reader should see the intention from the name, not infer it from the control
flow. When one function is used for several intentions, split it:

| intention | shape |
|---|---|
| it must be there | `fetch(k)` returns the value or raises |
| it may not be there | `search(k)` returns found or not-found |
| is it there | `has(k)` returns a boolean |

A function whose caller must inspect the result to learn which of these happened is
three functions wearing one name, and it is where defensive code breeds.

## Isolation is the mechanism

The moment two components share a mutable resource, an error in one can corrupt the
other, and the boundary you drew on the diagram does not exist. Communicate by
passing values. Share nothing you can copy. A boundary that is not enforced by the
language or the runtime is a comment.
