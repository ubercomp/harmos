# Principles

Every source is listed in `docs/sources.toml`, with a URL and a hash where a copy can
be fetched and by title alone where it cannot. `harmos sources --fetch` puts the
fetchable ones in `docs/sources/`, which git ignores, and verifies each, and the gate
fails on an entry no document cites. Nothing here cites a file that only exists on one
machine.

Eight sources, one claim: **a system you can hold whole is a system you can change.**
Everything below is an argument about how to keep a system holdable while it grows.

They disagree about the mechanism, and that is why all eight are needed.

| source | how to stay holdable | what it costs |
|---|---|---|
| Kay, VPRI STEPS | collapse the line count: find the few concepts the domain has, build the notation, count lines of meaning | you must design a language, which is harder than implementing one |
| Popek & Goldberg 1974 | stack layers instead of widening one, under exact conditions that keep a layer free | a layer that breaks the conditions degrades the whole tower |
| Armstrong 2003 | bound what must be correct; isolate the rest and let it crash under supervision | you must give up defensive code and in-place recovery |
| Van Roy 2006 | layer the means of expression and always reach for the weakest layer that works | the strong layers stay available, so reaching too far is always possible |
| Simon 1962, 1969 | near-decomposability: the structure complexity must have to be understandable at all | the decomposition is approximate, and the residual coupling is where the surprises live |
| Goodhart 1975, Meadows 2008 | put the feedback where the decision is, and assume the measure will be gamed | no metric measures the thing you actually want |
| Lamport 1978, Fischer Lynch Paterson 1985, Waldo 1994, Shapiro 2011 | state the assumption the network forces, then build on only that | every guarantee across machines costs a round trip, a coordinator, or a weaker guarantee |
| Moseley and Marks 2006, Codd 1970, Hickey 2013, Helland 2015, Kreps 2013, Elm | keep the facts immutable and in order, and derive every view, the screen included | a view is a recomputation, and the log must be kept |

---

## 1. Count lines of meaning, keep every optimization removable

From STEPS, `docs/sources.toml` entry `steps-2012`. The target was the whole path from
end user to metal in 20,000 lines.
Frank, its document editor and UI, measured 17,358 lines with 10,055 counted as
*essential*; the rest was optimization and development convenience. Nile was about
1,565 lines, Maru about 4,400.

Two separate ideas live in that number and only one of them is the number.

**Lines of meaning are counted separately from optimization.** The system must run
with every optimization off and produce the same result. An optimization that cannot
be removed is not an optimization, it is the design. This is the discipline that
makes a line budget honest: you cannot buy headroom by calling code "the fast path".

Saint-Exupery states the target, writing about aircraft in *Terre des hommes*, 1939,
entry `saint-exupery-1939`:
perfection is reached not when there is nothing left to add but when there is nothing
left to take away. The surrounding passage is about a machine whose design has
converged until the engineering is invisible, which is the same claim as a removable
optimization. Subtraction is the operation; the budget is only the thing that forces
it.

### Terra preta: the claim, demonstrated

Kay's "architecture dominates materials" has a better proof than any of his own
examples, and it is roughly two thousand years old. The account is Glaser's, entry
`glaser-terra-preta`.

Amazonian soils are famously poor: deeply weathered, acidic, leached, and unable to
hold what is added to them. Yet scattered through the basin are patches of *terra
preta*, half a metre to two metres deep, intensely fertile, between five hundred and
two and a half thousand years old, and fertile still. They are anthropogenic. People
made them.

What they made them from was refuse. Charcoal from low-temperature smouldering,
potsherds, fish and animal bone, ash, excrement, food waste. Every input was worthless
and locally abundant. The charcoal does the work, and not as a nutrient but as a
*structure*: a porous lattice with enormous internal surface area that holds cations
against leaching and houses microbial communities, and that does not decompose on any
timescale that matters.

So: worthless materials, arranged into a lattice, produce permanent fertility on a
substrate that cannot otherwise hold any. That is the claim, demonstrated by people
with no metallurgy, and it outlived the society that made it.

Read onto this bundle, the rules are not expensive inputs. Not a larger model, not
more context, not new tooling. They are a structure imposed on materials already lying
around, which are commits, files, tests and names. The checks cost milliseconds. What
persists is the lattice, and here the lattice is the commit loop and the amendment
procedure.

The honest caveat is the timescale. Terra preta was built by centuries of continuous
habitation, not by a decision, and the analogy flatters anyone expecting a result
inside a sprint. What made it work was people doing the same small thing in the same
place for a very long time, which is the argument for a loop that runs on every commit
rather than a review that happens quarterly.

**20,000 was never about lines.** It was the size of a system one person can hold
whole, so that every change is made with the whole in view. Lines were the proxy
available in 1970. The proxy is still useful because it is the only thing a budget
can mechanically enforce, and because the head doing the editing now has a published
size: a context window, around ten tokens per line, with effective attention well
below the advertised limit.

**Find the kernel close to the needs, then make the language.** STEPS's own finding
was that implementing a language is far easier than designing one. So the notation
comes *after* the facts it names exist, and the model's cheap implementation is spent
on design iterations rather than on a first draft that fixes the vocabulary too early.

**The description is the source.** A system that can be regenerated from its own
description has a real test for whether the description is complete: regenerate and
compare behaviour. The oracles must run without the generator, or the generator
grades its own work.

> `rules/30-budget.md`, `rules/50-late-binding.md`

## 2. Recursion is how you get power without size, and it has conditions

Popek and Goldberg, *Formal Requirements for Virtualizable Third Generation
Architectures*, CACM 17(7), July 1974. `docs/sources.toml` entry
`popek-goldberg-1974`.

This is the paper for "the conditions for recursive virtualization". It defines three
properties a layer must have:

- **Equivalence.** A program running under the layer has an effect identical to
  running on the bare machine, *excepting* resource availability and timing.
- **Resource control.** The layer completely controls its resources: nothing under it
  reaches a resource it was not given, and the layer can take back what it allocated.
- **Efficiency.** A statistically dominant subset of operations executes *directly*,
  with no intervention by the layer. This is the clause that excludes emulators and
  interpreters from the definition.

**Theorem 1.** A layer can be built when the *sensitive* operations are a subset of
the *privileged* operations. Sensitive means it changes or observes the allocation of
resources or the mode you are in. Privileged means it traps when attempted from
below. So: everything that matters must be interceptable, or you cannot build the
layer at all.

**Theorem 2, the one about recursion.** A machine is recursively virtualizable if
it is virtualizable *and* a layer without timing dependencies can be built for it.
The depth of the stack is then bounded only by resources, since each copy occupies
space. The proof is almost trivial once stated: a layer guarantees an identical
environment for a large class of programs, so you need only show the layer itself
belongs to that class. The programs excluded from that class are exactly the ones
that are resource-bound or timing-dependent.

**The fallback is named too.** When sensitive operations are not all privileged, you
relax to a *hybrid*: interpret more, execute less directly. More architectures
qualify, and you have knowingly traded the efficiency property away. The PDP-10 is
the worked example: it cannot host a true monitor, because one instruction that
returns to user mode is sensitive but not privileged, yet it can host a hybrid.

### What this means away from hardware

Every abstraction layer in software is a claim to these three properties, and most
layers are hybrids pretending to be virtual machines. The paper gives you the
vocabulary to say which, and a design rule:

- **Before adding a layer, name its sensitive operations and check each one traps.**
  An operation that the layer below can perform without the layer noticing is a leak,
  and the layer's guarantees are void in exactly that case. A sandbox with one
  unmediated syscall, an ORM with a raw-SQL escape hatch, a transaction that some
  writer bypasses, an effect system with an unchecked `unsafePerformIO`: all the same
  bug, stated precisely.
- **Keep the common path direct.** If the layer intervenes on the dominant operation,
  you built an interpreter. That is sometimes right, but it must be a decision with
  the cost written down, not a discovery made under load.
- **No timing dependencies, or the stack stops at one.** Timing dependence is what
  makes a layer non-composable. This is why `sleep`-based synchronization, wall-clock
  ordering, and benchmarks-as-correctness are not local sins: they cap the depth of
  everything built above them.
- **Depth is bounded by resources, and that is the only legitimate bound.** If your
  layers stop composing for any other reason, one of the three properties is broken.

### Where a guarantee can live

Saltzer, Reed and Clark, *End-to-End Arguments in System Design*, 1984.
`docs/sources.toml` entry `saltzer-reed-clark-1984-end-to-end`. A function placed in
a lower layer is complete only if the endpoints that need it could not check it
themselves. Reliable delivery inside the network does not spare a file transfer the
check that the file arrived whole, so the check belongs at the endpoints, and the
lower layer may offer it only as an optimization. Read with the three conditions: a
layer that promises a guarantee it cannot verify end to end is a hybrid that has not
said so, and callers will discover which side of it they are on. Put the guarantee
where it can be verified, and let the layer below carry only what it can keep.

> `rules/40-virtualization.md`

## 3. Bound what must be correct; let the rest crash under supervision

Armstrong, *Making reliable distributed systems in the presence of software errors*,
PhD thesis, Royal Institute of Technology, 2003. `docs/sources.toml` entry
`armstrong-2003`.

The thesis is organised around a single question: how do you build a system that
behaves reasonably when the software is wrong, given that eliminating all software
error in a large system is unsolved. The answer has four moves.

**Hierarchy of tasks.** Organise the work so that the top-level task is full service
and each lower task is a simpler, more achievable, reduced service. Try the top task.
On failure, do not repair in place: abort and attempt the simpler task. Simpler tasks
are performed by simpler software, so the chance of success rises as ambition falls.
As things degrade, the goal shifts from offering service to protecting the system and
recording why it failed.

**Isolation is the mechanism, not a nicety.** Fault isolation is *the* problem to
solve, because different parts are written to different standards and errors must not
propagate. The moment two components share a mutable resource, an error in one can
corrupt the other. Six requirements fall out: concurrency, error encapsulation, fault
detection, fault identification, code upgrade, stable storage.

**Let it crash. Let some other process fix it.** Exceptions happen when the runtime
does not know what to do; errors happen when the *programmer* does not know what to
do. In the second case there is no sensible code to write, so write none. Handle the
failure in a different process, on a different machine if need be. Hardware failure
is deliberately coerced into looking like software failure so there is one mechanism,
not two. The payoff is a clean separation: workers do the job and carry the bugs,
supervisors know how to start, stop and restart, and supervisor logic turns out to be
generic while worker logic is specific.

**The evidence came first, from Tandem.** Gray, *Why Do Computers Stop and What Can
Be Done About It?*, 1985. `docs/sources.toml` entry `gray-1985-why-computers-stop`.
Measured failures of systems built to be fault tolerant. The software faults that
reached production were mostly transient, failing under one timing and passing under
the next, which he named Heisenbugs. The cures he draws are the ones Armstrong later
built a language around: fail fast, so a fault is contained at the point of
detection; process pairs, so a second copy with the same state takes over; and
transactions, so a restart begins from a consistent state. A retry in place would
have re-run the damaged state. A restart from the pair did not.

**Do not program defensively.** Checking inputs everywhere is a cost with no
benefit: validate at the boundary where data enters the system, then trust it. A
function given arguments outside its specification *should* crash. If the
specification does not say what to do, raise an exception rather than guessing, so
that an observed exception becomes synonymous with a specification gap.

**Identify the error kernel.** The first act of system design is deciding which part
must be correct and which part is allowed to be wrong. Everything outside the kernel
can fail without endangering the whole. This is the budget rule for correctness
effort, and it is the same move as counting lines of meaning: declare a small thing
and defend it.

**Intentional programming.** A reader should see what was intended from the names,
not infer it from the control flow. His example is a dictionary lookup used for three
different intentions, so the fix is three functions: one that fetches and crashes if
absent, one that searches and reports absence, one that tests. Guessing the caller's
intention is how error handling gets tangled with the normal case.

### Running it

Armstrong's six requirements end with code upgrade and stable storage, which are the
operator's two, and three later sources carry the argument to the day the system is
live. Hamilton, *On Designing and Deploying Internet-Scale Services*, 2007,
`docs/sources.toml` entry `hamilton-2007-internet-scale`, is the operability checklist
from someone who ran the systems: expect failures and design for them, version
everything, make it operations-friendly, and automate the response rather than the
page. The SRE book, *Site Reliability Engineering*, 2016, entry
`sre-book-2016-monitoring`, gives the four signals, latency, traffic, errors and
saturation; alerting on the symptoms a user suffers rather than on causes; and the
error budget, which turns reliability from a virtue into a number that decides between
the next feature and the next fix. Nygard, *Release It!*, 2018, entry
`nygard-2018-release-it`, names the stability patterns, timeouts, bulkheads, circuit
breakers and bounded queues, each a place where a failure is contained instead of
propagated, which is this section's isolation implemented in the middle of a request.
Dean and Barroso, *The Tail at Scale*, 2013, entry `dean-barroso-2013-tail`, supply the
reason deadlines are not optional: at scale the slow one percent is reached on every
request, so a system is as slow as its slowest part unless it is designed not to wait.

> `rules/60-supervision.md`, `rules/68-operations.md`

## 4. Reach for the weakest layer that works

Van Roy, *Convergence in Language Design: A Case of Lightning Striking Four Times in
the Same Place*, FLOPS 2006. `docs/sources.toml` entries `vanroy-2006-convergence`
and `vanroy-2009-paradigms`.

Four projects, four unrelated problems, four independent teams, one structure. Fault
tolerance gave Erlang. Secure distributed programming gave E, by way of Actors and
KeyKOS. Network-transparent distribution gave Mozart and Oz. Teaching programming as
one discipline gave the Oz reconstruction. All four converged on a language in four
layers, in this order:

1. **A strict functional core.** All four start here.
2. **Deterministic concurrency.** Dataflow or event-loop; no race conditions
   possible, and as easy to reason about as the functional layer. Erlang skips it.
3. **Asynchronous message passing.** All four have it. This is where nondeterminism
   enters, because the next writer is chosen nondeterministically.
4. **Shared mutable state.** Three of four have it, all three reluctantly, usually
   behind a transaction. E skips it. It is kept because without true mutable state
   you lose modularity, and state-threading tricks are not expressive enough to
   replace it. This layer is not one thing, and the next-but-one section takes it
   apart.

Convergence from four directions is the strongest evidence available that this
ordering is not taste. The design rule it yields is blunt: **reach for the weakest
layer that solves the problem, and pay for a stronger one only when you must.** Each
step outward buys expressiveness and costs the ability to reason. Most code wants
layers one and three; layer four is a few places, named, and usually transactional.

**Message passing is the correct default for concurrency, not shared state.** That is
his explicit conclusion, and it matches Armstrong's isolation argument arriving from
the reliability side.

### Layer four deserves a taxonomy, not a lock

Van Roy notes that three of his four projects put shared state behind a
*transactional* interface, Erlang through Mnesia and Oz through a transactional
object store with a family of coherence protocols, and then does not follow the hint.
Clojure follows it, and is the most developed exploration of layer four in a
general-purpose language. Primary sources are Hickey's *Are We There Yet?* and the
Clojure reference on refs, atoms and agents; for the typed half, Harris, Marlow,
Peyton Jones and Herlihy, *Composable Memory Transactions*, `docs/sources.toml` entry
`harris-stm-2005`.

Two decompositions do the work.

**Identity, state, value.** A reference is an *identity*. Its state at an instant is
an immutable *value*. The identity's history is a succession of values. Time becomes
something the program states rather than something mutation implies. Nothing is
edited in place; a reference is moved from one value to the next.

**Coordination against synchrony.** Layer four is one word for four different needs,
and the mechanism should be chosen by the need:

| | uncoordinated | coordinated |
|---|---|---|
| synchronous | compare-and-swap cell (`atom`) | transaction (`ref`, `dosync`) |
| asynchronous | serialized owner (`agent`) | rarely wanted; usually a design error |

The rule that falls out is "reach for the weakest layer that works" applied *inside*
layer four. Most state is a single uncoordinated cell. A transaction is for when two
or more identities must change together and no reader may see one without the other.
An asynchronous owner is for when the caller must not block and the update may land
later.

**The load-bearing insight: transactional state is only affordable because layer one
is real.** A transaction needs a consistent snapshot and a cheap retry. With
persistent, structurally shared immutable values, a snapshot is a pointer and a retry
costs re-running pure code. With mutable data, a snapshot is a deep copy and a retry
cannot be undone. That is why transactional memory bolted onto a mutable-memory
language disappoints, and why it reads as natural in Clojure and Haskell.

**The data structures that make a snapshot a pointer.** Okasaki, *Purely Functional
Data Structures*, 1996, and Bagwell, *Ideal Hash Trees*, 2001. `docs/sources.toml`
entries `okasaki-1996-purely-functional` and `bagwell-2001-ideal-hash-trees`. A
persistent structure keeps every version reachable and shares all of each version
that did not change, so an update copies one path from root to leaf and nothing
else. Okasaki supplies the discipline and the amortization arguments that make this
cheap; Bagwell's hash array mapped trie, a wide trie keyed by hash bits with a bitmap
per node, is the shape under Clojure's maps and most persistent collections since.
This is why a reference that holds an immutable value and changes by replacement is
not a performance sacrifice: replacement costs a path, a snapshot costs a pointer,
and a retry costs re-running pure code.

So Van Roy's ordering is not a preference list. It is a **precondition chain**: how
strong a layer four you can afford is set by how pure layer one actually is. In the
vocabulary of §2, the transaction layer inherits its equivalence and efficiency
properties from the layer beneath it, which is why skipping straight to shared state
in a language of mutable objects produces a layer that satisfies none of the three
conditions.

**Haskell supplies the other half.** `TVar` with `retry` and `orElse` makes *blocking*
composable, which locks provably are not: two separately correct lock-based operations
cannot be combined into one correct atomic operation without opening up both
implementations. That is the strongest available argument against locks as a
primitive, and it is about composition rather than performance. The type system also
keeps effects out of a transaction, which Clojure asks you to do by discipline.

**Why it is underexplored, stated fairly.** The field went two other ways: outward to
layer three, with actors, channels and queues, or stayed at a crude layer four with
locks plus a database as the only transactional thing in the system. In-process
coordinated transactional state, with the coordination need *classified* rather than
assumed, is rare outside those two languages. The classification is the transferable
part even where transactions are unavailable: most code that reaches for a lock wanted
a compare-and-swap cell, and most code that reaches for a queue wanted a single owner.

**The limits, so this is not oversold.**

- Side effects inside a transaction are a bug, because transactions retry. Clojure
  defers them to commit; Haskell makes them untypeable. Neither lets you ignore it.
- It is single-process shared memory. It does not replace layer three and does not
  cross a machine boundary. Mnesia and Oz's object store solved the distributed case
  with protocols, which is a different and more expensive thing.
- Contention and write skew are real. A long transaction over a hot reference
  degrades, and a read-heavy transaction can livelock without a barging policy.
- There is no durability. The D in ACID needs a log, which is why the database stays.

### The creative extension principle

The test for when a new concept is justified, from Felleisen, used to reconstruct the
Oz design: **a new concept is needed when programs start getting complicated for
reasons unrelated to the problem being solved.** Precisely: when encoding the concept
in the existing language requires *nonlocal* transformations, and adding it to the
language reduces those to *local* ones.

This is the decision procedure the STEPS rule was missing. "Find the kernel, then
make the language" says what to build and not when. The creative extension principle
says when: not when a concept would be elegant, but when its absence forces edits
spread across unrelated places. Threading a parameter through nine functions that do
not care about it is the signature. So is a flag checked in four modules, or an error
code every caller must re-wrap. Each one is the language telling you a concept is
missing.

The converse is the stronger half, because it is the one that gets ignored: if the
encoding is local, you do not need the concept, and adding it is accretion with good
intentions.

### No ambient authority

E's security model is the resource-control condition from §2 taken seriously. Every
reference is a capability: unforgeable, and inseparably both a designation of a thing
and the permission to operate on it. The only way to obtain one is for something that
already holds it to pass it to you, which Miller states as *connectivity begets
connectivity*. There is no ambient authority: code cannot do something merely because
of where it is running.

The anti-pattern is named in the paper, and it is the one everybody actually uses: in
Unix a program holds all the authority of the user who ran it. Under the Principle of
Least Authority each entity gets just enough authority to do its work, and the
destructive reach of malicious or merely buggy code largely goes away.

For anything that runs code it did not write, including an agent harness, this is the
whole game. A tool that receives a path receives authority over that path and no
other. A capability passed in beats a permission checked at the call site, because
the first cannot be forgotten.

> `rules/45-layer-order.md`

## 5. Near-decomposability is why any of this is possible

Simon, *The Architecture of Complexity*, 1962, later chapter 4 of *The Sciences of
the Artificial*. `docs/sources.toml` entry `simon-1962-architecture`.

Simon asks why complex systems are understandable at all, given that a system of n
parts has n² possible interactions. His answer is that the complex systems that
survive are **hierarchic** and **nearly decomposable**: they are composed of
subsystems, and interactions *within* a subsystem are strong and frequent while
interactions *between* subsystems are weak and rare.

Two consequences, both load-bearing:

- **Short-run behaviour of a subsystem is approximately independent of the others.**
  So you can reason about one part without holding all parts.
- **Long-run behaviour depends on the others only in aggregate.** So the interface
  between parts can be a summary rather than the full detail.

That pair is the licence for every abstraction anyone has ever drawn. It is why a
module boundary works, why Armstrong's isolated processes can be reasoned about one at
a time, and why Popek and Goldberg's layer conditions are worth stating: a sound layer
is an engineered near-decomposition, and the three properties are the conditions under
which the decomposition holds.

**The word doing the work is "nearly".** Decomposition is approximate, never exact.
There is always residual coupling, and that residue is where the surprises live:
shared clocks, shared memory pressure, shared failure domains, the one caller that
knows how the callee is implemented. A design that claims exact decomposition has
simply not found its leak yet. This is the same caution as the hybrid case in §2,
arriving from the other side.

**Parnas supplies the engineering criterion.** *On the Criteria To Be Used in
Decomposing Systems into Modules*, 1972. `docs/sources.toml` entry
`parnas-1972-criteria`. Two decompositions of one program, one by the steps of the
computation and one by the design decisions each module hides, and only the second
survives a change of representation. The criterion is to hide the decision likely to
change behind an interface that is not, which is Simon's weak-interaction boundary
stated as something a designer can do on Monday. It also names the failure: a module
whose interface exposes its data layout is one part wearing two names.

**His other contribution here is the watchmaker.** Two watchmakers assemble the same
watch; one builds stable subassemblies of ten parts and combines them, the other
threads all thousand parts in one sequence and starts over whenever interrupted. The
first finishes. Evolution and engineering both favour stable intermediate forms, which
is the argument for the walking skeleton in `rules/20-bootstrap.md` and for committing
early and often: a chain of states that each stand up beats one long assembly that is
only valid at the end.

**And bounded rationality**, which Meadows takes from him directly. A decision maker
has limited information and limited attention and satisfices rather than optimises.
Stated in 1955 about people; it is now a literal specification of the thing writing
the code. A context window is a bound on rationality with a published size.

> `rules/40-virtualization.md`, `rules/20-bootstrap.md`

## 6. Put the feedback where the decision is made, and expect the measure to be gamed

Two findings, from different people, and the second is the reason the first needs care.

**Goodhart's law.** When a measure becomes a target, it ceases to be a good measure.
Stated about monetary policy in 1975 and true of every threshold in this document. A
line budget is a target the moment it is enforced, so the question is never whether it
will be gamed but whether the cheapest way to satisfy it is the thing you wanted.

The known cheats here are written down rather than hoped against: splitting files to
dodge a count, moving code into a generated or excluded path, deleting comments
instead of simplifying code, weakening a test until it passes, bypassing the hook.
Hence counting *meaning* rather than text, printing what each check is for, and
providing an escape hatch that leaves a record. An escape hatch with provenance beats
one without, and both beat a rule so tight it must be beaten.

The corollary is to distrust indicators of effort. Lines written, tasks closed, tests
added and tokens spent are all effort. The result is a system someone can hold whole
and change correctly, and no available metric measures that, which is why the checks
measure proxies and say so.

**Feedback belongs where the decision is made.** Meadows, *Thinking in Systems*, 2008,
and her *Leverage Points*, 1999. `docs/sources.toml` entries `meadows-leverage-points`
and `ostrom-2009-nobel`.

Her case is a Dutch housing development where identical houses had the electricity
meter in the hall in some and the basement in others. Consumption was thirty percent
lower where the meter was visible. No parameter changed, no incentive changed; a loop
was completed at the point of decision.

That single observation is the most consequential design decision in this bundle. It
is why the checks run in the pre-commit hook rather than in continuous integration.
Same information, moved to the moment of the choice. Generalised: a type error beats a
test failure beats a production alert beats a dashboard, and a consequence landing on
someone other than the person who can fix it is a missing loop with extra steps.

Her ordering of intervention points, from parameters up through rules and goals to
paradigms, is a heuristic from practice and has never been validated. Treat only the
operative distinction as sound: changing a rule, or who sees what and when, beats
tuning a constant or adding a buffer to absorb the problem.

**Do not become the dependence.** Her sharpest observation for anything that assists:
a helper that relieves symptoms while the underlying capability atrophies creates
dependence, and then more of the helper is required. If an agent is the only thing that
can navigate a codebase, the codebase has become unholdable and the dependence is the
symptom, not the solution. Work so the system's own capacity is restored, then step
back.

**On commons she is superseded.** *Thinking in Systems* offers privatise or regulate.
Ostrom documented hundreds of commons that survived for centuries under neither,
governed by their own users, and derived eight design principles empirically. Three
bear directly here: the people affected by a rule participate in changing it, which is
the amendment procedure; sanctions are graduated rather than absolute, which is why a
failing check names a cause and offers a recorded exception instead of simply
blocking; and governance is nested in layers, which is Simon's hierarchy and Popek and
Goldberg's recursion arriving a fourth time, from political economy.

> `rules/70-feedback.md`, `rules/05-constitution.md`

## 7. The network forces assumptions; state them before building

Four results, each a boundary no design crosses, and together the reason a
distributed system is a different kind of program rather than a larger one.

**There is no now.** Lamport, *Time, Clocks, and the Ordering of Events in a
Distributed System*, 1978. `docs/sources.toml` entry `lamport-1978-time-clocks`. The
only order a distributed system has is happened-before: an event precedes another
when both are on one process in that order, or when one is the sending of a message
the other receives. Everything else is concurrent, and a total order is a convention
the system imposes with logical clocks, not a fact it observes. A design that reads a
wall clock to decide what happened first has a timing dependency in the sense of §2,
and it is wrong by exactly the skew it did not measure.

**Consensus cannot be guaranteed.** Fischer, Lynch and Paterson, *Impossibility of
Distributed Consensus with One Faulty Process*, 1985. `docs/sources.toml` entry
`fischer-lynch-paterson-1985`. In an asynchronous system where one process may stop,
no protocol reaches agreement in every run. Every working protocol buys its way out
with an assumption, usually a timeout treated as a failure detector and a majority
that stays reachable, and the assumption is where it fails. The rule is to write the
assumption down where the protocol is chosen, so that its violation is a condition
the system expects rather than an incident.

**A remote call is not a call.** Waldo, Wyant, Wollrath and Kendall, *A Note on
Distributed Computing*, 1994. `docs/sources.toml` entry `waldo-1994-note`. Latency,
memory access, partial failure and concurrency make a remote object different in kind
from a local one, and an interface that hides the difference does not remove it; it
moves it to the caller, who finds out at the worst time. This is the equivalence
condition of §2 failing by construction. No layer makes the network behave like the
machine, so a layer that claims to is a hybrid, and the honest interface is a message
with a reply that may not come.

**Converge without coordinating where you can.** Shapiro, Preguiça, Baquero and
Zawirski, *A comprehensive study of Convergent and Commutative Replicated Data
Types*, 2011. `docs/sources.toml` entry `shapiro-2011-crdt`. A replicated type whose
merge is commutative, associative and idempotent reaches the same state on every
replica once every update has reached every replica, with no coordinator and no
consensus. Counters, sets, registers and sequences all have such forms. The rule that
follows is the layer rule of §4 applied across machines: coordinate only for what
must be exclusive, a unique name or a balance that may not go negative, and let
everything else converge. Immutable values make the merge definable, and structural
sharing makes it affordable.

**Together.** Name the assumption, then build on only that: which failures are
assumed away, how time is ordered, what is exclusive and therefore coordinated, and
what merely converges. Those four answers are the distributed half of
`docs/DESIGN.md`, and a system without them has a dependence on luck.

> `rules/65-distribution.md`

## 8. The system is a log of facts, and every view is a function of it

One idea stated five times, for complexity itself, the database, the pipeline and the
interface: keep the facts, immutable and in order, and derive everything else. The
screen is a derivation like any other, and what the person does at it is a fact
written back.

**Complexity is state, and most state is accidental.** Moseley and Marks, *Out of the
Tar Pit*, 2006. `docs/sources.toml` entry `moseley-marks-2006-tar-pit`. Essential state
is what the user cares about; accidental state is everything kept for performance or
convenience, and it is where the complexity lives. Their prescription is functional
relational programming: essential state as relations, essential logic as pure
functions over them, and accidental state derived and discardable. Read with §1, it
is the line between meaning and optimization drawn through the data rather than the
code.

**Facts, not places.** Codd, *A Relational Model of Data for Large Shared Data Banks*,
1970, and Hickey, *The Datomic Information Model*, 2013. `docs/sources.toml` entries
`codd-1970-relational` and `hickey-2013-datomic-model`. Codd separated what is stored
from how it is stored, so a program asks for facts and never for a place. Datomic
takes the next step: a fact is an entity, an attribute, a value and the transaction
that asserted it, and it is never updated in place, only retracted by a later fact.
The database is then a value, any past state is a query away, and a reader holds a
consistent snapshot without a lock. This is the identity-and-value rule of §4 applied
to the store, and it is why the store can be a persistent tree.

**Append-only changes everything.** Helland, *Immutability Changes Everything*, 2015,
and Kreps, *The Log*, 2013. `docs/sources.toml` entries `helland-2015-immutability`
and `kreps-2013-the-log`. Helland's survey is that every layer that scaled did so by
giving up update in place: log-structured stores, immutable files, versioned records,
and accountants who do not use erasers. Kreps names the structure they share, the
ordered append-only log, as the unifying abstraction: every table, index and cache is
a materialized view of it, and a replica is a consumer that has read to a point.
Kleppmann, *Designing Data-Intensive Applications*, 2017, and *Turning the database
inside-out*, 2015, `docs/sources.toml` entries `kleppmann-2017-ddia` and
`kleppmann-2015-inside-out`, carry the argument to its end: the database's own
internals, log, index and view, are the architecture of the whole system, turned
inside out.

**The interface is a view, and FRP is how that was learned.** Elliott and Hudak,
*Functional Reactive Animation*, 1997, and Czaplicki, *Elm*, 2012, and *A Farewell to
FRP*, 2016. `docs/sources.toml` entries `elliott-hudak-1997-fran`, `czaplicki-2012-elm`
and `czaplicki-2016-farewell`. Fran made time a first-class value: a behaviour is a
function of time, an event is a stream of occurrences, and an animation is composed
from them rather than updated by them. Elm brought that to interfaces and then, in
its most useful contribution, removed the signals. The architecture that survived is a
model, an update that is a pure function of the model and a message, and a view that
is a pure function of the model. That is the log and the view again, inside one
process, with the person's actions as the log.

### The interface, from the people who made it

The rule they agree on is the one above: show the state, make the action a fact, and
keep the loop short. Each is a `docs/sources.toml` entry.

- **Engelbart**, *Augmenting Human Intellect*, 1962, `engelbart-1962-augmenting`. The
  interface is part of the system's capability, not a skin on it. Human and tool are
  one loop, and the tool is designed to raise what the human can hold.
- **Sutherland**, *Sketchpad*, 1963, `sutherland-1963-sketchpad`. The picture is a view
  of a model held as constraints, and manipulating the picture edits the model. The
  model-view cut and direct manipulation, in one thesis.
- **Ingalls**, *Design Principles Behind Smalltalk*, 1981, `ingalls-1981-smalltalk`.
  Everything a value, every value an object the person can inspect and change, late
  binding throughout, and a system small enough for one person to understand.
- **Shneiderman**, *Direct Manipulation*, 1983, and *The Eyes Have It*, 1996,
  `shneiderman-1983-direct` and `shneiderman-1996-eyes`. Continuous representation of
  the object of interest, physical actions instead of syntax, reversible operations
  with immediate feedback; and for information, overview first, zoom and filter,
  details on demand.
- **Porter and Duff**, *Compositing Digital Images*, 1984,
  `porter-duff-1984-compositing`. The one graphics result that is a rule rather than a
  technique: store colour premultiplied by coverage and compositing is algebra; store
  it unpremultiplied and every blend is a bug at the edges.
- **Victor**, *Magic Ink*, 2006, and *Up and Down the Ladder of Abstraction*, 2011,
  `victor-2006-magic-ink` and `victor-2011-ladder`. Most software is information
  software, so the design question is what the person needs to see, with interaction
  as the last resort; and understanding a system means moving between the concrete
  instance and the abstraction over it, with the interface showing both.
- **Norman**, *The Design of Everyday Things*, and **Tufte**, *The Visual Display of
  Quantitative Information*, `norman-2013-everyday-things` and
  `tufte-1983-visual-display`. Affordances, mappings and feedback from the one;
  data-ink, small multiples and the lie factor from the other. In print, and quoted
  rather than relied on.

> `rules/67-log-and-view.md`

## Cut along the joints

Every separation in this document is a cut: meaning from optimization, kernel from
periphery, layer from layer, identity from value, artifact from history, portable core
from agent-specific adapter. In each case the cut is what made the rest possible.

Plato states the rule and the failure together, at *Phaedrus* 265e, entry
`plato-phaedrus`. Socrates gives as
his second principle "division into species according to the natural formation, where
the joint is, not breaking any part as a bad carver might". The image is doing real
work. A joint is a place where the material is already
weakly held; a cut there costs nothing and holds forever. A cut across a strong
interaction costs forever.

Simon supplies the criterion Plato leaves to taste. Interaction should be strong and
frequent inside a part and weak and rare between parts, which tells you whether you
found a joint or invented one. And his qualifier is the honest part: the decomposition
is only *near*, there is always residual coupling, and a design claiming a clean cut
has merely not located its leak.

The practical consequence, which `rules/45-layer-order.md` turns into a procedure:
finding the joint is the work, and the cut is trivial once found. A boundary proposed
before anyone has listed what crosses it is a guess. Nearly every bad module boundary
in software is a confident cut made where no joint was, and everything built after it
inherits the error.

## Prune to grow, and keep the cut material in the system

Gotsch, syntropic agroforestry, worked out in Bahia from the 1980s. The claim is that
a managed system should accumulate order, complexity and biomass over time rather than
deplete it. Entropic agriculture exports fertility and must buy it back as inputs;
syntropic agriculture cycles it and needs fewer inputs each year.

Two operations carry the whole practice, and both invert an intuition.

This is the same claim as terra preta in §1, arriving from the living half of the
system rather than the mineral half: fertility is a product of process and structure,
not of inputs bought and applied.

**Pruning is the main intervention, and it is hard and frequent.** Cutting a plant back
increases its vigour: it responds with new growth, light reaches the strata beneath it,
and the system is driven forward through succession. Pruning is not damage limitation
and not tidying. It is the mechanism of growth.

**The cut material stays.** Chop and drop. What comes off the canopy lands on the soil
and becomes the substrate for everything below. Nothing is carried away. The biomass is
the system's capital, and moving it downward is the point of the cut.

Read onto a codebase, this reframes the budget from austerity to cultivation:

- **A limit is a pruning regime.** Hitting it is the signal to cut, and cutting is what
  keeps the system vigorous. An unpruned system does not stay the same size; it
  accretes mass and loses order, which is exactly entropic growth. The budget exists to
  force the cut, not to cap ambition.
- **The cut material must stay, transformed.** Prose you delete becomes a test. A
  duplicate you collapse becomes a named concept. A comment you remove becomes a better
  name or an assertion. Documentation is inside the budget and tests are outside it
  precisely so the cut has somewhere to land: understanding moves from explanation into
  something executable instead of being discarded. See `rules/25-guide.md`.
- **All strata at once.** A syntropic planting puts emergent, high, medium and low
  species in together, each taking a different share of the light, and manages the
  consortium by pruning as succession advances. That is the layer ordering in §4: you
  do not get to plant only the canopy, and the lower strata are not a later phase.
- **Nothing is a weed.** An unwanted plant is an indicator of a condition. A clone
  finding, a dangling reference, a comment flagged as narration: each reports a
  condition of the system rather than an enemy to remove. Read what it indicates before
  reaching for the knife.

The honest limit of the analogy is that a codebase has no photosynthesis. Biomass
accumulates in a forest because energy arrives from outside for free, and nothing
equivalent arrives in a repository. What corresponds to the sun is attention, and it is
scarce and paid for. So the cycling matters more here than there: there is no surplus
to waste, which is the argument for the budget rather than against it.

## The rules bind their author

This bundle is subject to every rule it imposes. Not for symmetry: it is the only
test available. A rule its author is exempt from has never been exercised, and a check
nobody has watched fail is a check nobody knows is wired.

So the gate runs over the rules, the skills and the tools exactly as it runs over any
project. The bundle sits inside its own line budget with its documentation counted.
Its duplicated structure is found by its own clone detector, its repeated tables are
produced by its own generator, and its reading order is verified by its own guide
check against its own import graph.

The same shape appears twice more above, and the three are one idea. A description
that can rebuild its system is a description that has been tested. A layer that can
host a copy of itself is a layer whose guarantees are real. A rule that governs its
own author is a rule that has been paid for. In each case the recursion is not
decoration; it is the only way to find out whether the thing works, because any weaker
test leaves the top level unexamined.

Both directions of the loop are required. The description generates the system and the
system's behaviour tests the description; the rules govern the practice and the
practice amends the rules. A description nothing is built from is a wish, and a system
with no description is a dependence.

The uncomfortable corollary: every defect in the bundle is a defect in the argument.
When the clone check finds a duplicate in the clone checker, or the reference check
finds a file the guide promised and nobody wrote, that is the mechanism reporting
correctly on its author. Those are the most informative failures available, because
they are the only ones that test the whole stack at once.

## Where they meet

**Smallness is not an aesthetic, it is the precondition for all the rest.**
Isolation boundaries you cannot see, you cannot place. Layer conditions you cannot
check, you do not have. Leverage points in a system you cannot hold whole get pushed
backwards.

**Duplication is the specific disease of agent-written code.** A human who writes
both copies remembers the other exists. A model that retrieves one copy edits it and
never sees the other. Writing a fresh copy is the locally safe move inside one
context window, because modifying shared code risks callers that are not visible. So
the usual accretion is not a discipline failure, it is the predictable output of
bounded attention, and it compounds: more lines, less of the system in view, more
reason to copy. A reinforcing loop, and the place to break it is the information
flow, by making "this already exists, here, in this shape" arrive at commit time.

**Two independent tests for adding anything.** Popek and Goldberg ask whether a new
layer is *sound*: does it trap every sensitive operation, does the common path stay
direct, is it free of timing dependence. Felleisen and Van Roy ask whether it is
*needed*: does its absence force nonlocal edits. A layer can be sound and unnecessary,
which is most frameworks, or necessary and unsound, which is most escape hatches.
Both questions get answered in writing before the layer exists.

**The layers are a precondition chain, not a ranking.** Each one is affordable only
because of a property of the one beneath. Transactional state is cheap only over
immutable values. Isolation is real only if nothing is shared mutably across the
boundary. A layer composes with copies of itself only if it is free of timing
dependence. So a violation low in the stack is never local: it silently removes an
option higher up, and the cost appears as a design that "had to" use locks.

**Three loops, in order of leverage.** The commit loop is the fastest and the only
one that runs unconditionally, so the checks live there. The description loop is
slower: the design document is maintained first and the code follows, with
regeneration as the test. The constitution loop is slowest and strongest: it governs
how the other two may change, and it needs entrenchment, because an amendment
procedure without limits is just a loophole.

**One honest exchange rate.** Twelve clear concepts at 25,000 lines beat six tangled
ones at 15,000. The count is kept because it is enforceable, not because it is the
goal. The goal is that the next person, or the next context window, can hold the
thing whole and change it with the whole in view.
