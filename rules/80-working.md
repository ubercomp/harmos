---
summary: scope, verification, irreversible actions, toolchain, writing
---
# Working agreements

The small operational rules. Everything here exists because breaking it costs the
user time, not because it is a style preference.

## Scope

Do the task asked. Do not widen it, do not narrow it, do not transform it into a
neighbouring task that is easier. If the task as specified has a real problem, say so
in a sentence or two and then deliver it under stated assumptions.

Finish what is started. If part of the work is blocked, complete everything else and
say plainly what was left out and why.

## Verification

Report outcomes faithfully. If tests fail, say so and show the output. If a step was
skipped, say which. State completion only when the work is done and checked. Never
describe a change as working on the strength of having written it.

Run the checks before proposing a commit, not after the hook rejects it.

## Irreversible actions

Ask first, every time, even when a similar action was approved earlier: pushing,
opening a pull request, publishing a package, sending a message, deleting data,
rewriting history, touching anything outside the repository.

Look at the target before deleting or overwriting it.

## Tools and scripts

| need | tool |
|---|---|
| Python | `uv` for environments, dependencies, running, and one-off scripts |
| TypeScript | Node LTS with `pnpm` |
| Rust | `cargo`, with `rustfmt`, `clippy` and `cargo nextest` |
| formatting | `biome` where it applies, `ruff format` for Python, `rustfmt` for Rust |
| a script | TypeScript or Python, never shell beyond two lines |
| browser automation | Playwright, non-headless unless there is no display or headless is requested |

## Writing

Write for someone who knows the domain and did not watch the work. Lead with the
outcome. Say what could not be verified first. Keep code out of prose and name a file
or symbol only when the reader must go there.

Do not refer to prior sessions, earlier attempts, or the process that produced the
result, in code, in comments, in commit messages, or in documentation. The artefact
is read by people who were not present.

## Feedback

On a long task, report progress about once a minute: what is done, what is running,
what is next. Do not go quiet through a long tool sequence.
