---
name: harmos-layer-check
description: Decide whether a proposed abstraction, wrapper, sandbox, transaction, scheduler, plugin host, or interpreter should exist. Use before adding any layer. Answers two independent questions, is it sound and is it needed, and writes both answers down.
summary: before adding any abstraction
---
# Layer check

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

Two questions, both answered before the layer exists. A layer can be sound and
unnecessary, which is most frameworks, or necessary and unsound, which is most escape
hatches. See `rules/40-virtualization.md` and `rules/45-layer-order.md`.

## Question one: is it needed?

Felleisen's test. Express the thing *without* the layer and look at the diff you
would have to make:

- **Nonlocal**, spread across places that do not otherwise relate, then the concept
  is missing and the layer is justified.
- **Local**, then you do not need it. Stop. Adding it is accretion with good
  intentions and it spends budget on nothing.

Signatures of a real need: a parameter threaded through functions that ignore it; a
flag tested in unrelated modules; an error every caller unwraps and re-wraps; the
same three-step sequence everywhere a thing is used; one requirement changing files
in unrelated directories.

Write the answer as one sentence naming the nonlocal change the layer removes. If you
cannot write that sentence, the answer is no.

## Question two: is it sound?

Popek and Goldberg's three properties. Answer all three in writing.

**Equivalence.** What runs under the layer behaves as it would without it, except for
resources and timing. List the observable differences. Differences beyond those two
mean callers will eventually need to know which side of the layer they are on, which
is the leak that makes an abstraction a liability.

**Resource control.** List the layer's sensitive operations: everything that changes
or observes what is allocated, what mode you are in, or who may act. For each, show
it traps, meaning the layer necessarily sees it.

| sensitive operation | how it traps | reachable around the layer? |
|---|---|---|

Any row answering yes to the last column voids the layer's guarantees in exactly that
case. Either close it or stop claiming the guarantee. Prefer closing it by
construction: pass a capability rather than checking a permission, so the check
cannot be forgotten at a call site.

Also show the layer can reclaim what it handed out.

**Efficiency.** Name the dominant operation and show it executes directly, with no
intervention by the layer. If the layer sits in the hot path of the common case, you
built an interpreter.

## Timing

State that the layer has no timing dependencies, or that it has them. This is the
condition for composing with copies of itself, and depth bounded by resources is the
only legitimate bound. Timing dependence caps the depth of everything above, so it is
never a local decision. A layer that crosses a machine boundary also answers the four
questions in `rules/65-distribution.md`: failures assumed away, order, what is
exclusive, what converges.

## If a property fails

Say **hybrid** and write down which property you gave up and what it buys. Interpret
more, execute directly less. That is a legitimate decision and an illegitimate
accident.

## Output

Add to `docs/DESIGN.md`: the one-sentence necessity answer, the sensitive-operation
table, the dominant operation, and the timing statement. Four short items. If they
cannot be written briefly, the layer is not understood well enough to add.
