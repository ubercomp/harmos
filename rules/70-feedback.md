---
summary: put feedback where the decision is made, and assume every measure will be gamed
---
# Feedback and measures

Sources: Goodhart 1975, Meadows 2008, Ostrom 2009. See `PRINCIPLES.md` §6.

## Put the feedback where the decision is made

The most common malfunction is a loop that closes too late to matter, and restoring it
is usually cheaper than restructuring anything. Identical houses, electricity meter in
the hall rather than the basement, thirty percent less consumption. No parameter and
no incentive changed; a loop was completed at the point of decision.

This is why the checks run in the pre-commit hook and not in continuous integration.
Apply it generally:

- A type error beats a test failure beats a production alert beats a dashboard.
- A cost that appears in the editor beats one that appears in a report.
- The consequence must land on whoever chose it. A check whose output goes to someone
  other than the person who can fix it is a missing loop with extra steps.

## Assume the measure will be gamed

When a measure becomes a target it stops being a good measure. Before adding a rule,
write down the cheapest way to satisfy it without doing the work. If that path is
easier than the intended one, redesign the rule so the easiest satisfying move is the
one you wanted.

The known cheats against the checks in this bundle:

| cheat | why it fails the purpose |
|---|---|
| splitting one file into several | the count is lines, not files |
| moving code into a generated, vendored or excluded path | the exclusion list is the thing being gamed |
| deleting comments to improve the ratio | the ratio is against lines of meaning, so deleting code is what moves it |
| weakening a test until it passes | the tests are the record of what was decided |
| `--no-verify` | removes the only unconditional loop |
| a "because", a URL or a ticket-shaped token in a comment that gives no reason | the audit keeps it and the ratio still counts it; the reader finds a reason-shaped sentence with nothing in it |
| one paragraph per line in documentation | prose has no formatter, so the line count is weakest here; the purpose is text someone can hold, and a two-hundred-word line is not that |
| one sentence in the guide naming every path | coverage is a substring search and passes; the purpose was a reading order, which a list is not, and the order check still applies |

Each satisfies a check and defeats it. `rules/05-constitution.md` forbids them by name,
and every check prints what it is for so the purpose is never invisible. The gate also
lists every change to the rules, the hook and the policy file, with each moved value,
so an amendment is loud even when it is legitimate.

## Distrust indicators of effort

Lines written, tasks closed, tests added and tokens spent measure effort. The result is
a system someone can hold whole and change correctly, which no available metric
captures. The checks measure proxies; treat them as proxies and do not optimise them
for their own sake.

Keep standards absolute. A standard set from recent performance sags, and the system
drifts. Let the best actual result raise a threshold; never let the worst lower it.

## Prefer structural change to tuning

Changing a rule, or changing who sees what and when, beats tuning a constant or adding
a buffer to absorb the problem. Before proposing a fix, say which it is.

| weak, and common | stronger, and usually available |
|---|---|
| tune a constant, raise a limit, add a retry | change who sees what, and when |
| add a cache or queue to absorb the problem | change the rule that permits the problem |
| reorganise the files | name the concept that was missing |
| add a check at one call site | move the check to where the operation is defined |
| write a document asking people to remember | make the mistake impossible or loud |

If the stronger move is out of reach, say so and take the weaker one knowingly.

## Graduated response, and participation

From Ostrom's design principles for institutions that lasted:

- **The people affected by a rule participate in changing it.** Here that is the
  amendment procedure in `rules/05-constitution.md`.
- **Sanctions are graduated, not absolute.** A failing check names the cause, states
  its purpose, and offers a recorded exception. A gate with no legitimate exception
  gets bypassed, and a bypass leaves no record.
- **Governance is nested.** Project rules sit inside the bundle's rules, which sit
  inside the constitution, each amendable only under the one above.

## Do not become the dependence

A helper that relieves symptoms while the underlying capability atrophies creates
dependence, and then more of the helper is required. If an agent is the only thing that
can navigate a codebase, the codebase has become unholdable and the dependence is the
symptom rather than the solution.

Work so the system's own capacity is restored: smaller, better named, better tested,
documented in its own vocabulary, with a reading order. Then step back.
