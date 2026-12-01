---
summary: 20,000 lines of meaning, no duplication, almost no comments
---
<!-- harmos: allow exposition because the rule quotes the words it forbids -->
# Budget

Under 20,000 lines of meaning, all languages together, for the whole system.

## What is counted

**Lines of meaning.** Non-blank, non-comment lines in the included paths, measured from
the syntax tree rather than by regex, so a comment is a comment in every language. Prose
has no syntax tree and no formatter, so a line of it is 88 characters of a paragraph,
and the count does not depend on where the author pressed return. This is the STEPS
measure: Frank was 17,358 lines with 10,055 essential.

**Everything you wrote, in every language.** One number for the system, not one per
language. A problem solved by moving code from TypeScript to Python is not solved.

**A patch is the lines it adds.** A patch carried against code you did not write (a
vendor's driver, an upstream kernel) is counted by its added lines and by its message,
which is prose; the lines it removes and the context around them are the patched code's.

## What is outside the count, by decision

Only these, and each one is listed explicitly in `harmos.toml` where the exclusion is
visible and diffable:

- Third-party dependencies you did not write.
- Generated code, where the generator and its input are counted instead.
- Tests. They are the oracle, not the system. Budget them separately if at all.
- Optimizations, counted in their own column, under the rule below.

Adding a path to `exclude` to get under the limit is rule beating. If a limit is
wrong, raise it in a commit that says why. That is legitimate and recorded.

## Optimizations are counted separately and must be removable

The system must run with every optimization off and produce the same result. Caches,
indexes, batching, prebuilt artifacts, fast paths: each is marked, counted in its own
column, and has a switch that turns it off. An optimization that cannot be removed is
not an optimization, it is the design, and it belongs in the main count.

## Duplication

Zero tolerance for duplicated structure, because duplication is the specific failure
mode of code written through a context window: the copy you did not retrieve does not
get edited. The clone check prints the shared shape so the abstraction is visible
rather than guessed.

When the check reports a group:

1. Look at the printed skeleton and name the concept the copies share.
2. If the concept is real, extract it once and call it from both sites.
3. If the copies are coincidentally similar, an allowance goes at the site: a comment
   `harmos: allow clones because <reason>`, covering the next definition or the
   whole file. The gate lists every new allowance at commit time and refuses one
   without a reason. The decision is the user's: the agent proposes the sentence and
   writes it only when told to, with the reason the user gives. In stealth the
   allowance is an `[[allow]]` entry in the hidden policy, with the same reason, since
   a comment would name the tool. Never widen the threshold instead.

Three near-identical implementations mean the abstraction was missed, not that the
threshold is too strict.

## Comments

In general, do not comment. The code says what it does; a comment that repeats it is
a second copy that will drift.

Write a comment only for what the code cannot say:

- **Why**, when the reason is not derivable: a workaround and what breaks without it,
  an invariant the types do not express, a reference to a specification, a ticket, a
  CVE, or a measurement that justifies a choice.
- **A doc comment on a public interface**, stating the contract and the exceptions it
  raises.
- **A machine-readable pragma**: `biome-ignore`, `noqa`, `# type:`, `#[allow]`.

Never write a comment that:

- Restates the line below it.
- Narrates history: what it used to be, what was tried, what a prior session did,
  what changed and when. That is what the commit log is for, and the log is accurate.
- Labels an obvious region: `// imports`, `# main`, `// constructor`.
- Is commented-out code. Delete it. It is in the history.
- Is a `TODO` with no issue reference. Either do it or file it.

The check counts the ratio and names each spurious comment with its category. It is
not a style opinion; it is the same anti-duplication rule applied to prose. A file
whose comments are deliberate, a transcript or a worked example, carries
`harmos: allow comments because <reason>` at its top, on the user's say-so.

## When the budget binds

Perfection is reached not when there is nothing left to add but when there is nothing
left to take away. Hitting the limit is the signal to prune, not to request more room.

Pruning is how the system stays vigorous, not a penalty applied to it. And the cut
material stays: what you remove from one place lands in another, lower down, as
something the rest of the system can use. Prose becomes a test. A duplicate becomes a
named concept. A comment becomes a better name. Nothing of value is carried away, which
is why documentation sits inside this budget and tests sit outside it. In order of
leverage: find the concept that several places are circling and name it once; delete
a feature; remove a layer that was not earning its keep; replace framework
scaffolding with the few lines you actually use. Only then raise the number, in a
commit that says what was tried.
