---
name: harmos-failure-review
description: Audit how a system behaves when its software is wrong. Use before shipping, after an incident, or when error handling has grown tangled. Finds the error kernel, the defensive code, the swallowed failures, and the unsupervised processes.
summary: before shipping, or after an incident
---
# Failure review

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

The question is not whether the code is correct. It is how the system behaves when it
is not, given that eliminating all error in a large system is unsolved. See
`rules/60-supervision.md`.

## 1. Name the error kernel

What must be correct, and what is allowed to be wrong. If `docs/DESIGN.md` does not
say, that is the first finding: correctness effort spread evenly spends it all and
defends nothing.

For each part, state which side it is on. Then check the kernel is actually small and
actually defended, and that nothing outside it can corrupt something inside it.

## 2. Find the defensive code

Search for and report each one. Every hit is a line to delete, not improve.

| pattern | why it is wrong |
|---|---|
| input validation that repeats a guarantee the caller already made | cost with no benefit; validate once at the boundary |
| `catch` that logs and continues with a degraded value | converts a loud failure into a silent wrong answer |
| a default returned for an unexpected case | guesses what the specification did not say |
| a broad exception type around a block not written to fail | hides the failures you did not predict |
| a retry around an operation that is not idempotent | turns one failure into several effects |

Grep for the local spellings: `except Exception`, `catch (e)`, `.unwrap_or(`,
`?? default`, `if err != nil { return nil }`, `rescue`, `try:` with `pass`.

For each, decide where the failure *should* be handled, which is a supervisor or a
boundary, and move it there.

## 3. Check every boundary is real

Isolation is the mechanism, not a nicety. A boundary not enforced by the language or
the runtime is a comment.

- List what is shared mutably across a boundary. Each item is a path by which an
  error in one part corrupts another.
- Confirm that what crosses a boundary is a value, not a reference into someone
  else's state.
- Confirm authority arrives as an argument rather than from the ambient context. See
  `rules/45-layer-order.md`.

## 4. Check every long-lived thing is supervised

For each process, task, worker, connection, or subscription:

| thing | who notices it died | how it restarts | what happens if it keeps dying |
|---|---|---|---|

An empty cell is the finding. A thing with no supervisor is a single point of failure
regardless of how carefully it was written. A restart loop with no bound is a thrash
waiting for load; bound it and escalate to the simpler task. The filled table is the
runbook, kept beside `docs/DESIGN.md` under `rules/68-operations.md`.

## 5. Check the hierarchy of tasks exists

When the full task cannot be performed, what simpler task runs instead? Name the
reduced service. "It returns an error to the user" is a legitimate answer only if
something is still protecting the system and recording why.

Confirm the error log survives the crash. In exceptional circumstances the system may
fail, but it must never lose the information that says why.

## 6. Check the names state intentions

Find each function whose caller must inspect the result to learn what happened, and
split it: one that must succeed and raises, one that reports absence, one that tests.
A single name covering all three is where defensive code breeds.

## Output

A table of findings, most severe first, each with the file, the pattern, and the
specific move: delete, move to the supervisor, split the name, or add the boundary.
Do not fix them in the same pass as the audit unless asked.
