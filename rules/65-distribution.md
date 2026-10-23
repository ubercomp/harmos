---
summary: state the assumptions the network forces, order by happened-before, coordinate only what is exclusive
---
# Distribution

Sources: Lamport 1978, Fischer, Lynch and Paterson 1985, Waldo 1994, Shapiro 2011.
See `PRINCIPLES.md` §7. Everything here applies the moment two processes that can fail
independently exchange messages, across a network or across a socket on one machine.

## Write the assumptions down first

Before the first message is sent, `docs/DESIGN.md` answers four questions in a table:

| question | the answer names |
|---|---|
| which failures are assumed away | crash-stop, crash-recovery or Byzantine, and how many at once |
| how time is ordered | happened-before, and the logical or hybrid clock that carries it |
| what is exclusive | the names, balances and sequences that need a coordinator, and which protocol |
| what merely converges | the state that is a replicated type, and its merge |

A system that cannot fill the table has not been designed. It has been started.

## There is no now

The only order is happened-before: same process in sequence, or send before receive.
A wall clock is for people and for expiry, never for deciding what happened first.
Reading one for correctness is a timing dependency under `rules/40-virtualization.md`,
and it caps everything built above.

## Consensus is bought, not had

No protocol agrees in every run when one process may stop. Each working protocol
assumes something, usually a timeout read as a failure and a majority that stays
reachable. Name the assumption where the protocol is chosen, and treat its violation
as a condition the system expects rather than an incident.

## A remote call is a message

Latency, partial failure and concurrency cannot be hidden behind a local interface;
hiding them moves them to the caller. Every crossing is a message with a reply that
may not come, named as such in the vocabulary, and every message is idempotent or
carries the identifier that makes redelivery harmless. The honest layer says which
side of the network a caller is on.

## Coordinate only what is exclusive

State that is a replicated type with a commutative, associative and idempotent merge
converges on its own. Reserve the coordinator for what must be exclusive: a unique
name, a balance that may not go negative, a sequence with one writer. Everything put
behind consensus that did not need it is a round trip on every operation and a single
point of unavailability, which is the layer rule of `rules/45-layer-order.md` across
machines.

## The error kernel across machines

`rules/60-supervision.md` holds, with one addition: the supervisor is on another
machine, and it can only suspect a failure, never observe one. Design the restart to be
safe when the suspected process is in fact alive.
