---
summary: reach for the weakest layer; add a concept only when the fix would be nonlocal
---
# Layer order, and when a concept is justified

Source: Van Roy 2006, and Felleisen's creative extension principle. See
`PRINCIPLES.md` §4. `rules/40-virtualization.md` says when a layer is *sound*; this
file says which layer to reach for and when a new concept is *needed*.

## Reach for the weakest layer that works

Four layers, in this order. Four independent projects solving four unrelated problems
converged on it, so treat departures as needing a reason.

| layer | what it gives | what it costs |
|---|---|---|
| 1. pure functions over immutable values | reasoning is substitution; testable with no setup | cannot express interaction |
| 2. deterministic concurrency: dataflow, streams, one event loop per unit | concurrency with no race conditions, as easy to reason about as layer 1 | no nondeterministic arrival |
| 3. asynchronous message passing between isolated units | real concurrency, isolation, distribution for free | nondeterministic interleaving enters here |
| 4. shared mutable state | modularity, which nothing else provides | coherence cost, and every reader must now reason about time |

Layer four is four different needs wearing one name. See "Inside layer four" below
before picking a mechanism for it.

Work in layer 1 by default. Use layer 3 for anything that interacts. Layer 4 is for
a few named places, and it belongs behind a transaction or a single owner.

Specific consequences:

- **Message passing is the default for concurrency, not shared state.** Pass values
  between isolated units. Reach for a lock, a shared buffer or a mutable singleton
  only after saying why layer 3 does not work.
- **A function that could be pure and is not is a defect**, even when it works. It
  costs every future reader the question of what else it touches.
- **Mutable state that escapes one owner needs a name and a reason** in
  `docs/DESIGN.md`. Global mutable state with neither is the most common cause of
  code that cannot be held whole.
- **Do not reach past a layer for convenience.** Using shared state to avoid
  designing a message is the single most common way a small system stops being small.

## Inside layer four

Classify each piece of mutable state before choosing a mechanism, and record the
classification in `docs/DESIGN.md`. Two questions decide it:

- **Coordinated?** Must this change together with another piece of state, such that
  no reader may ever see one changed without the other?
- **Synchronous?** Must the caller see the new value before continuing?

| | uncoordinated | coordinated |
|---|---|---|
| synchronous | a compare-and-swap cell. The default, and most state | a transaction over the identities involved |
| asynchronous | one owner that serializes updates | almost always a design error; re-read the question |

Rules that follow:

- **Default to a single compare-and-swap cell.** Most code that reaches for a lock
  wanted this. Most code that reaches for a queue wanted a single owner.
- **Use a transaction only when you can name the identities that must move
  together.** If you cannot list them, the state is uncoordinated and a transaction
  is cargo.
- **Reach for a mutex only when none of the four boxes fits**, and say why in the
  commit message. Locks do not compose: two separately correct lock-based operations
  cannot be combined into one correct atomic operation without opening up both
  implementations.
- **Separate identity from value.** A reference holds an immutable value; change it by
  replacing the value, never by editing in place. This is not style. It is what makes
  a snapshot a pointer and a retry cheap, and therefore what makes everything above
  affordable. Persistent structures make it cheap in turn: an update copies one path
  from root to leaf and shares the rest.
- **No side effects inside a transaction.** Transactions retry. If a transaction must
  cause an effect, defer the effect to commit.
- **Keep transactions short and avoid one hot reference.** A long read-heavy
  transaction over contended state can livelock.
- **Transactional memory does not cross a process boundary.** It is single-process
  shared memory. Distribution is layer 3 plus a protocol, or a database. Durability
  needs a log, so the database stays.

In a language without transactions the classification still applies, and it is the
part worth carrying: pick the mechanism from the coordination need, not from habit.

## The layers are a precondition chain

Each layer is affordable only because of a property of the one beneath it.
Transactional state is cheap only over immutable values. Isolation is real only if
nothing is shared mutably across the boundary. A layer composes with copies of itself
only if it has no timing dependencies.

So a violation low in the stack is never local. It silently removes an option higher
up, and the cost shows up later as a design that "had to" use locks. When reviewing a
layer-four choice, check layer one first: if the values are mutable, the weaker
mechanisms were never actually available.

## Where to cut

Every separation in these rules is a cut: meaning from optimization, kernel from
periphery, layer from layer, artifact from history. Divide according to the natural formation,
where the joint is, not breaking any part as a bad carver might. The phrasing is
Plato's at *Phaedrus* 265e, `docs/sources.toml` entry `plato-phaedrus`, and the point is that a joint is where the material is
already weakly held. A cut there costs nothing and holds forever. A cut across a
strong interaction costs forever.

The criterion is Simon's. Inside a part, interaction should be strong and frequent.
Between parts, weak and rare. Parnas gives the same test from the designer's side: a
module hides one decision that is likely to change, and its interface is what is not.
Decompose by the decisions, never by the steps of the computation; a module whose
interface exposes its data layout is one part wearing two names. So before drawing a
boundary, list what crosses it:

- **How often does something cross?** A boundary crossed on every operation is in the
  wrong place. Move it until the common case is inside one part.
- **How much crosses?** If the interface needs the callee's internals to be
  understood, there is no boundary, only a label.
- **What is shared that is not in the interface?** A clock, a lock, memory pressure, a
  failure domain, an assumption about ordering. That residue is the real coupling and
  it is where the surprises will come from. Name it in `docs/DESIGN.md` rather than
  pretending the separation is clean.
- **Would a change to one side force a change to the other?** If yes, they are one
  part wearing two names.

Finding the seam is the work; cutting is trivial once it is found. A boundary proposed
before anyone has listed what crosses it is a guess, and a confident cut where no
seam exists is the most expensive mistake available, because everything built after it
inherits the error.

A separation that cannot be made cleanly is still worth making *explicitly*. Say which
interaction you are cutting through and what it costs, the way
`rules/40-virtualization.md` requires for a hybrid.

## The creative extension principle

Add a concept when, and only when, **programs are getting complicated for reasons
unrelated to the problem being solved**. The precise test:

> If expressing the thing requires **nonlocal** changes, the concept is missing. If
> the change is **local**, the concept is not needed and adding it is accretion.

Local means local to the need, not to the diff. A workaround that fits in one module
but that every other consumer of the same thing would have to repeat is nonlocal,
however small the diff is. Judge the change by where the need recurs.

Signatures of a missing concept, all of them nonlocal:

- A parameter threaded through functions that do not use it.
- A flag tested in several modules that otherwise share nothing.
- An error code every caller unwraps and re-wraps.
- The same three-step sequence appearing wherever a thing is used.
- A change of one requirement touching files in unrelated directories.

When you see one, stop and name the concept. Then the edit becomes local, which is
the confirmation that the concept was real.

The converse matters more because it gets ignored: **if the encoding is already
local, you do not need the abstraction.** A base class, a plugin point, a generic
parameter, or a configuration layer added because it might be needed is accretion
with good intentions, and it spends budget from `rules/30-budget.md` on nothing.

Pair this with the soundness check: a layer can be sound and unnecessary, which is
most frameworks, or necessary and unsound, which is most escape hatches. Answer both
questions in writing before the layer exists.

## No ambient authority

A reference should *be* the permission. Unforgeable, designating one thing, carrying
exactly the operations allowed on it, obtainable only from something that already
holds it.

- **Pass capabilities, do not check permissions.** A function that receives an open
  handle, a scoped client, or a bounded path cannot act outside it. A function that
  receives a name and consults a permission table can be called from somewhere that
  forgot to consult it.
- **No component acts by virtue of where it runs.** Authority arrives as an argument.
  Ambient authority is the Unix default, where a program holds everything its user
  holds, and it is the reason a single bug becomes total compromise.
- **Least authority, per component.** Give each part just enough to do its work.
  Narrow the handle at the boundary rather than widening it for the one caller that
  needs more.
- **This is the resource-control condition of `rules/40-virtualization.md`**, enforced
  by construction rather than by discipline. A capability cannot be forgotten at a
  call site, and a check can.
