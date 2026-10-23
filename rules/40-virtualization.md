---
summary: the three conditions a layer must satisfy
---
# Layers

Systems are recursive. Build upward in layers instead of outward in one wide layer,
but only add a layer that satisfies the three conditions. A layer that breaks them
degrades everything above it.

Source: Popek and Goldberg 1974. See `PRINCIPLES.md` §2 for the theorems.

## The three properties, as a checklist

Before adding an abstraction, a wrapper, a sandbox, a transaction, a scheduler, a
plugin host, or an interpreter, answer all three in writing:

**Equivalence.** What runs under this layer behaves as it would without it, except
for resources and timing. Name the observable differences. If there are differences
beyond those two, you have a translation layer, not an abstraction, and callers will
eventually need to know which side of it they are on.

**Resource control.** List the layer's sensitive operations: everything that changes
or observes what is allocated, what mode you are in, or who may act. For each one,
show that it traps, meaning the layer necessarily sees it. An operation reachable
from below without the layer noticing is a leak, and in exactly that case the layer
guarantees nothing. Also show the layer can reclaim what it handed out.

**Efficiency.** The dominant operation must execute directly, with no intervention.
If the layer sits in the hot path of the common case, you built an interpreter.

## The condition for stacking

A layer composes with copies of itself when it is virtualizable and has **no timing
dependencies**. Depth is then bounded only by resources, and that is the only
legitimate bound. If layers stop composing for any other reason, one of the three
properties is broken, and the break is a bug with a name.

Timing dependence is therefore not a local sin. `sleep`-based synchronization,
wall-clock ordering, a retry tuned to one machine's latency, a test that passes
because things happen fast enough: each one caps the depth of everything built above.

## Where a guarantee can live

A guarantee belongs at the endpoint that can check it. Reliable delivery inside the
network does not spare the receiver checking that the file arrived whole, so the layer
below may offer the check as an optimization and never as the guarantee. A layer that
promises what it cannot verify end to end is a hybrid that has not said so.

## When a condition fails, say hybrid and write down the cost

The honest fallback is to interpret more and execute directly less. More designs
qualify; you have traded efficiency away. That is a legitimate decision and an
illegitimate accident. Record which property you gave up and what it buys.

## Leaks to recognise

All the same bug, stated precisely as a sensitive operation that does not trap:

- A sandbox with one unmediated syscall.
- An ORM with a raw-SQL escape hatch that bypasses its invariants.
- A transaction some writer goes around.
- An effect system with an unchecked escape.
- A cache no invalidation path reaches.
- A permission check in the caller instead of the callee.
- A remote interface that looks local. See `rules/65-distribution.md`.

## Apply it to the agent too

The agent is a layer over the project, and the project's checks are a layer over the
agent. The gate is the trap: it is the mechanism by which the sensitive operation,
committing, cannot happen without being seen. This is why the hook may not be
bypassed. Bypassing it does not break a convention, it breaks the one property that
makes the whole arrangement composable.
