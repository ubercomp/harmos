---
name: harmos-leverage-review
description: Diagnose a system as a system before changing it. Use when a problem keeps coming back, when a fix is being chosen, or when a process is producing the wrong result reliably. Finds the missing feedback loop, the gamed measure, and the wrong goal.
summary: a problem keeps coming back
---
# Leverage review

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

People inside a system usually sense where the leverage is and then push it the wrong
way. This skill is the check against that. It applies to code, to a process, to a
team, and to the agent's own workflow. See `rules/70-feedback.md`.

## 1. State the structure before the fix

Write these four lines before proposing anything:

- **Stocks.** What accumulates. Lines of code, open issues, latency, trust, unmerged
  branches, untested paths.
- **Flows.** What adds to and drains each stock, and at what rate.
- **Loops.** Which flows are driven by the stock they feed. Name each as reinforcing
  or balancing.
- **Delays.** Where information arrives later than the decision that needed it.

Most recurring problems are visible here: a reinforcing loop nobody named, or a
balancing loop whose feedback arrives too late to balance anything.

## 2. Say which lever the proposed fix pulls

Weakest to strongest: parameters, buffers, stock-and-flow structure, delays,
balancing loops, reinforcing loops, information flows, rules, self-organization,
goals, paradigms.

| weak, and common | strong, and available |
|---|---|
| tune a constant, raise a limit, add a retry | change who sees what, and when |
| add a cache or queue to absorb the problem | change the rule that permits the problem |
| reorganise the files | name the concept that was missing |
| add a check at one call site | move the check to where the operation is defined |
| write a document asking people to remember | make the mistake impossible or loud |

If the fix pulls a weak lever while a strong one is available, say so and propose the
stronger one. If the strong one is out of reach, say that too, and take the weak fix
knowingly.

## 3. Look for the missing information flow

The most common malfunction, and usually the cheapest to repair. Her case: identical
houses, meter in the hall instead of the basement, thirty percent less electricity.
The intervention was not a parameter, it was moving feedback to where the decision is
made.

Ask: who makes this decision, what do they see when they make it, and what would they
need to see? Then move the information, not the incentive.

Prefer, in this order: a type error, a check at commit time, a failing test, a CI
failure, a dashboard, a report nobody opens.

## 4. Name the cheat before shipping the rule

Any rule you add will produce behaviour that satisfies it and defeats its purpose.
Write down the cheapest way to satisfy the rule without doing the work. If that path
is easier than the intended one, redesign the rule so the creative response moves
toward the purpose.

Then check the rule states what it is for, and that there is a legitimate escape
hatch that leaves a record. An escape hatch with provenance beats one without, and
both beat a rule so tight it must be beaten.

## 5. Check the goal and the measure

- What is this system's actual goal, as revealed by what it optimises rather than
  what it says? They differ more often than not.
- Is the measure a proxy for the result or a measure of effort? Lines written, tasks
  closed, tests added, and tokens spent are effort.
- Is the standard absolute, or is it being set from recent performance? A standard
  influenced by recent results sags, and the system drifts to low performance.

## 6. Check for dependence

If this system only works while something is continuously propping it up, the prop
is a symptom. The agent-specific case: if the agent is the only thing that can
navigate the codebase, the codebase has become unholdable. Work so the system's own
capacity is restored, then step back.

## Output

Four lines of structure, the lever the fix pulls, the missing loop if there is one,
the predicted cheat, and the recommendation. Keep it under a page.
