---
summary: keep the facts immutable and in order, derive every view from them, and make a user action a fact
---
# The log and the view

Sources: Moseley and Marks 2006, Codd 1970, Hickey 2013, Helland 2015, Kreps 2013,
Elliott and Hudak 1997, Czaplicki 2012 and 2016. See `PRINCIPLES.md` §8.

## Facts, not places

The system's essential state is a set of facts: entity, attribute, value, and the
transaction that asserted it. A fact is never updated in place; a later fact retracts
it. The store is then a value: any past state is a query, a reader holds a snapshot
without a lock, and a replica is a reader that has caught up to a point.

Before the first table, `docs/DESIGN.md` says which state is essential and which is
derived. Derived state is accidental: a cache, an index, a denormalized copy, a
screen. It can be discarded and rebuilt from the facts, and the rebuild is a pure
function. Anything that cannot be rebuilt is essential and goes in the log.

## One log, many views

Every table, index, cache and screen is a materialized view of the ordered log of
facts. A view is a pure function of the log up to a point, so two views of the same
point agree. Write the view as that function and let the log drive it, rather than
updating each view in its own code path. Where two views disagree, the one that is not
a function of the log is the bug.

## The interface is a view, and an action is a fact

The screen is a pure function of the model. A user action is a message applied to the
model by a pure update, and the screen is recomputed from the result. No state lives in
a widget. This is the model, update and view loop, the shape that survived once the
signal-based formulations had been tried. A form holding unsaved edits holds a draft,
which is itself a fact about the session; name it as one.

## Time is a fact too

Each fact carries the transaction that asserted it, and transactions are ordered, so
"as of" and "since" are queries rather than features. A clock reading is a fact
somebody asserted, and under `rules/65-distribution.md` it never orders anything.

## What this costs, and when not to pay it

A view is a recomputation and the log grows. Both are paid with optimizations under
`rules/30-budget.md`, incremental views and retention, which are removable, counted
apart, and never the design. A system whose state is one small value with one writer
may keep it as such and skip the log; say so in `docs/DESIGN.md` under the error
kernel.
