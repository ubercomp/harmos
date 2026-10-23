---
summary: who may change which rules, and what ratifies it
---
# Constitution

Rules for changing the rules. Read `PRINCIPLES.md` §4 for why this file outranks the
others: power over the rules is the real power, so the amendment procedure is the
highest-leverage thing in the bundle.

## Tiers

Who may change what, and what ratifies the change.

| tier | what | how it changes |
|---|---|---|
| constitution | this file | the user edits it, in a commit, by hand |
| rules | every other file in `rules/` | the agent proposes a diff, the user commits it |
| checks | the thresholds and commands in `harmos.toml` | a commit whose message states the reason |
| project | source, tests, docs | the agent, within the rules |

## Enforcement

The agent proposes. The checks decide, before the commit, not after. The user
ratifies by committing. Nothing here depends on the agent's goodwill, and nothing
here is a suggestion the agent may weigh against convenience.

- A check that fails is not advice. Fix the cause or amend the threshold in a commit
  that says why. Never pass `--no-verify`, never edit the hook to skip a step, never
  move code outside the counted paths to get under a limit. Those are rule beating
  and they are the failure mode this file exists to prevent.
- An escape hatch with provenance beats an escape hatch without one. Amending
  `harmos.toml` with a stated reason is legitimate. Silently widening `exclude` is not.

## Entrenchment

A tier changes only under ratification stronger than that tier itself requires. The
agent may not edit this file, `rules/`, or the hook as a side effect of another task.
If a task appears to require it, stop and say so.

## The rules bind their author

The rules bind their own author. A system that imposes a constraint is subject to it,
and a bundle of rules runs its own gate over itself.

This is not symmetry for its own sake. It is the only test available. A rule its
author is exempt from has never been exercised, and a check nobody has watched fail is
a check nobody knows is wired. The same argument appears twice more in this bundle: a
description that can rebuild its system in `rules/50-late-binding.md`, and a layer that
can host a copy of itself in `rules/40-virtualization.md`. All three say that the
recursion is where the evidence is.

Practically:

- Run the gate on the thing that defines the gate.
- When a check fails on its own implementation, that is the most informative failure
  you will get. Fix the cause and keep the check.
- A project may not hold its own tooling to a weaker standard than its product. If the
  tooling needs an exemption, the exemption is declared in `harmos.toml` with a reason,
  like any other.

## Provenance

Every commit records the rules in force when it was made, because the rules are in
the repository and the repository is versioned. "Which version of the rules allowed
this" is answerable from the history. Do not keep project policy anywhere that is not
versioned alongside the code it governs.
