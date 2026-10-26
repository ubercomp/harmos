---
name: harmos-bootstrap
description: Stand up a new project's commit gate before any feature code. Use right after the stack is chosen, or on an existing repo that has no .git-hooks. Creates .git-hooks/pre-commit, harmos.toml, wires core.hooksPath, and lands the first three commits.
summary: right after the stack is chosen
---
# Bootstrap

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

The gate goes in before the code. A project without an enforced commit loop accretes
from day one, and nothing added later recovers the lines already written without it.
See `rules/20-bootstrap.md`. A repository that already holds code is `harmos-adopt`'s
job, not this one's.

## 1. Establish the stack, then stop

Confirm the languages and the toolchain before writing anything, against the table in
`rules/80-working.md`. If the stack is ambiguous, ask. Everything below depends on it.

## 2. Commit one: the gate

Put the gate in as `README.md` describes under "Use in a project": both hooks copied
from the templates into `.git-hooks/` and made executable, the policy template at the
repository root, and `core.hooksPath` set to `.git-hooks`. Then fill in `[commands]` for
the chosen stack and leave every threshold at its default. Examples:

```toml
[commands]
format = ["pnpm biome format --write .", "uv run ruff format ."]
lint = ["pnpm biome check .", "uv run ruff check ."]
test = ["pnpm test", "uv run pytest -q"]
```

Install the formatter and test runner so those commands actually run. Then verify the
gate passes on the empty project:

```
harmos check
```

Record in `README.md` that a fresh clone must run `git config core.hooksPath
.git-hooks`, because the setting is per-clone and the next clone will not have it.

Propose this as commit one. Do not bundle anything else into it.

## 3. Commit two: the walking skeleton

The smallest end-to-end path that runs and is tested. One input to one output. A
path, not a layer, and no abstraction that is not yet forced. With it, a `GUIDE.md` of
one line naming the file to read, because the gate asks for a reading order as soon as
a counted file exists. The values the skeleton creates go into `docs/DESIGN.md` §2
first, with their fields marked essential or derived, before the code that spells
them, so the one decision that fixes the system's shape is made with the question
asked; commit three completes the description around them.

## 4. Commit three: the description

`README.md` saying what the system is for, and `docs/DESIGN.md` naming the concepts.
Invoke `harmos-describe` for this. The description is maintained first and the code
follows, so it exists before there is much code to describe.

## Stealth

If the tree is not yours to add files to, replace commit one with `harmos hide`:
the policy, the hook, the guide and the design live under the git directory and the
tree stays clean. Fill in `[commands]` in the hidden policy, confirm `harmos check`
passes with the `stealth` step running, and never name the tool in a commit message,
a comment or a file. Commits two and three still happen, with the guide and the design
written beside the policy.

## Checks

- Both hooks are executable and tracked in the repository, or under the git directory
  in stealth.
- `core.hooksPath` is set and the README says so.
- `harmos check` exits zero.
- `harmos check` actually fails when it should: plant a spurious comment in a file, run
  `harmos check`, watch the comments step refuse it, then remove it; run `harmos message`
  on a file holding a trailer that names a tool and watch it refused too. A gate nobody
  has seen fail is a gate nobody knows is wired.
- Each of the three is a separate commit, each proposed to the user.
