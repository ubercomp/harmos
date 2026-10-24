---
name: harmos-propose-commit
description: Run the full gate and propose a commit for the user to ratify. Use whenever a unit of work is finished and before any git commit. Never commits without approval.
summary: a unit of work is done
---
# Propose a commit

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

The checks run before the commit, not after, and the user ratifies by committing. See
`rules/10-commit.md` and `rules/05-constitution.md`.

## Procedure

1. **Read what you are about to stage.** `git status --short` and
   `git diff --stat`. Stage deliberately. Never `git add -A` without having read it.

2. **Run the gate yourself.**

   ```
   harmos check --staged
   ```

   This is the same gate the hook runs, moved earlier. Discovering a failure here
   costs one iteration; discovering it in the hook costs a confusing abort.

3. **Fix causes, never thresholds.** For each failure:

   | check | the fix |
   |---|---|
   | format | re-stage the reformatted files |
   | lint, test | fix the code |
   | comments | delete the comment, or replace it with the reason the code cannot state |
   | clones | invoke `harmos-shrink`: name the shared concept and write it once |
   | budget | invoke `harmos-shrink` |

   Never `--no-verify`. Never widen `exclude`. Never raise a threshold to pass. Those
   are rule beating and `rules/05-constitution.md` forbids them.

4. **Answer for the prose.** For each sentence in a changed module's opening docstring
   that states a property, name the test that fails when it stops being true, or delete
   the sentence. When `docs/DESIGN.md` §2 changed, say whether §1's out-of-scope list
   still holds. Both answers go in the proposal.

5. **Write the message.** Imperative, subject under 72 characters, body only when the
   why is not visible in the diff. No reference to sessions, conversations, prior
   attempts, or the process. The history is read by people who were not there. In
   stealth, the message does not name the tool either. The `commit-msg` hook refuses a
   subject over the limit and anything that names a tool, so write it right the first
   time.

6. **Branch if needed.** If on the default branch and this is more than a trivial fix,
   create a branch first.

7. **Propose, then wait.** Show the user the staged file list, the diff summary, and
   the exact message. Ask. Commit only after they say so.

## Never, without being asked

Push. Open a pull request. Publish. Tag. Rewrite history. Those are outward-facing
and irreversible, and approval for one does not carry to the next. Nor add a
`harmos: allow` comment on your own initiative: the user decides those, and the gate
lists each new one.

## If a threshold is genuinely wrong

Say so, propose the `harmos.toml` change as its own commit, and put the reason in the
message. An escape hatch with provenance is legitimate. A silent one is not.
