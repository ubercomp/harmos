---
name: harmos-describe
description: Write or maintain docs/DESIGN.md, the description the system is built from. Use at bootstrap, before adding a concept, and whenever the code and the document disagree. Produces the concept list, the layer map, the error kernel, and the budget.
summary: writing or fixing docs/DESIGN.md
---
# Describe

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

The description is maintained first and the code follows. It must be smaller than the
system and say what the system guarantees, not how it is spelled. See
`rules/50-late-binding.md`.

## The five sections

`docs/DESIGN.md` has these and no others.

### 1. What it is for

Two paragraphs. What problem, for whom, and what is explicitly out of scope. Out of
scope is the half people skip and the half that stops accretion.

### 2. Concepts

Ten to fifteen words, one line each, in a table. These are the words the code,
tests, documentation, interface, and commit messages use, with no synonyms.

Everything else in the system is a part of one of these or an operation on one.
If a word is not on the list, either add it deliberately or stop using it.

A concept that is a value lists its fields under its own heading, `### <word>`, in a
table whose second column is headed `essential or derived`. A field is essential when
nothing else determines it, and derived when it is a function of the others, in which
case the cell says of what and the field leaves the value to become that function.
The gate checks that every such table has the column and that every cell begins with
one of the two words, the way the guide check checks coverage without checking truth;
whether a marking is right is the review's.

Reject: `Manager`, `Helper`, `Util`, `Service`, `Handler`, `Base`, `Impl`. Those are
categories, not things, and they name the absence of a concept.

### 3. Layers

Which of the four layers each part lives in, weakest first. See
`rules/45-layer-order.md`.

| part | layer | why not weaker |
|---|---|---|

Every entry at layer 3 or 4 owes the "why not weaker" column. Shared mutable state
with no entry here is the most common cause of a system that cannot be held whole. A
part that talks across a network also fills the four-question table in
`rules/65-distribution.md`.

A row at layer 3 or 4 also answers what in the part runs without the layer. A pure
function inside a window module or a server module is its own row at layer 1, tested
with no display and no socket. The survey hints at these: for each library the policy
lists under `survey.layers`, the share of a module's definitions that never name it.

### 4. Error kernel

What must be correct, and what is allowed to be wrong. See `rules/60-supervision.md`.

State the kernel, the supervision boundaries, what restarts what, and what the
reduced-service task is when the full task fails. One short table.

### 5. Budget

The current count from `harmos budget`, the limit, and anything outside the count with
the reason it is outside. Update it when it changes; a stale number is worse than
none.

## Maintaining it

- Before adding a concept, apply the test in `rules/45-layer-order.md`: does its
  absence force nonlocal changes? If the edit is local, the concept is not needed and
  the document does not grow.
- When the code and the document disagree, the document is the bug report. Decide
  which is right, fix that one, and say which in the commit message.
- Every module opens with a short statement of what it maps to what and what it
  guarantees. That is the one prose that earns its lines.

## The test of a description

Could the system be rebuilt from this document alone, and would the rebuilt system
pass the same tests? Where the answer is no, the description is incomplete, and the
gap is where the next bug will live. You do not have to perform the rebuild to use
the question.
