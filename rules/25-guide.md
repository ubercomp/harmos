---
summary: every system has documentation and a GUIDE.md stating what to read in what order
---
# Documentation and the guide

Every system has documentation, and the documentation has an entrance.

## The constitution and the minutes

The system is a constitution: the code and the documentation together are what it
commits to, and they are counted together. Documentation is inside the line budget in
`rules/30-budget.md`, because prose that nobody can hold whole fails the same way code
does, and a system is not improved by moving its complexity into English.

The tests are the minutes of the assemblies that drafted it. They record what was
decided, in a form that still objects when it stops being true. **Tests are outside
the budget.** That exemption is the one lever here, and it is deliberate: an assumption
you were going to explain in a paragraph of prose costs nothing if you assert it in a
test instead.

So when you are about to write prose that says what the system guarantees, ask whether
it can be a test. If it can, write the test. The prose version costs budget and goes
stale silently; the test version is free and fails loudly. Reserve prose for what a
test cannot carry: why the thing exists, what it is for, and what to read first.

## GUIDE.md

Every system has a `GUIDE.md` at its root. It says what to read to understand the
system and in what order, with one or two lines on what each part is for and what it
guarantees.

It is not a table of contents and not an index. It is the order a competent stranger
should read the system in, chosen so that nothing is met before the thing it depends
on. In stealth it lives beside the policy under the git directory, is read into every
check from there, and has no co-change check. See `rules/55-growing.md`: the first encounter with a concept is its definition,
and the guide is where that order is declared for the system as a whole.

Requirements:

- **Start with what the system is for**, then the rules or constraints it operates
  under, then the parts, then how to verify what you read.
- **Every counted file appears**, or is listed under `guide.exempt` in `harmos.toml`.
  The policy file and the hook are exempt by construction, since the amendments step
  lists them. A file nobody is told to read is a file nobody reviews.
- **The order is consistent with the import graph**, dependencies first by default. A
  module's opening statement is its definition, so the descent from the entry point is
  a definition before use as well; `guide.order` in the policy declares which, or `any`
  for the author's own order, and the choice is an amendment the gate lists.
- **Say how long it takes.** A reader deciding whether to start deserves that.
- **Point at the tests** as the executable half, and say to prefer them where the
  prose disagrees.

## What can be guaranteed, and what cannot

Whether the guide's prose is *true* is not mechanically checkable, and pretending
otherwise would be the wrong kind of confidence. Five weaker properties are checkable
and together they catch the drift that matters:

| property | how |
|---|---|
| resolution | every path it names exists |
| coverage | every counted file is in the reading order or declared exempt |
| order | the declared direction holds against what each file imports |
| co-change | a commit that adds or removes a file must also touch the guide |
| description | a commit that lands a console script, a concept or a decision record must also touch the README |

The order check is the strong one, because it is the only one that tests a claim about
*understanding* rather than about bookkeeping. It is Steele's constraint mechanized:
you may use only what the reader already has.

Co-change is the crude one. It cannot tell whether the guide was updated *correctly*,
only that it was opened. That is still worth having, because the failure it prevents is
forgetting, not lying.

Accuracy is left to review. State that plainly rather than implying the gate covers it.

## Other documents

- `README.md`: what it is, how to install it, how to run the checks. For someone
  deciding whether to use it.
- `docs/DESIGN.md`: the concepts, the layers, the error kernel, the budget. For
  someone changing it. The `harmos-describe` skill specifies it.
- `docs/decisions/`: dated, immutable records of why one design was chosen over
  another. The one place where discovery order is the right order, per
  `rules/15-exposition.md`. Never edit one; supersede it.
- `CHANGELOG.md`: what changed between releases, if the system has releases.

No other documentation by default. A document created because it seemed thorough is
budget spent on something nobody reads, and it will contradict the code within a month.
