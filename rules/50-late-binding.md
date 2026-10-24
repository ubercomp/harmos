---
summary: name the concepts, design the notation last, the description is the source
---
# Vocabulary, late binding, expressiveness

## Name the concepts the domain actually has

Before writing the system, list its concepts. Ten to fifteen words, one line of
meaning each, in `docs/DESIGN.md`. Then use those words and no synonyms anywhere:
code, tests, documentation, interface, commit messages, conversation.

A synonym is a duplicate with no checker to catch it. Three names for one idea
produce three implementations, and a search for any one of them finds a third of the
call sites.

Signs the vocabulary is wrong, and all of them mean stop and fix the words:

- A word in the code that is not in the list.
- Two words in the list that are the same thing.
- A concept with no word, referred to by a phrase, a comment, or a type signature.
- A class or module whose name is a category rather than a thing: `Manager`,
  `Helper`, `Util`, `Service`, `Handler`, `Base`, `Impl`.

The `vocabulary` step sees the cheap half of the first two: a name bound at module
level, in two files of one language, to different kinds of thing or to literals of
different kinds. Two functions of one name that mean different things are left to
review.

## One kind of thing, composed from named parts

Prefer one kind of thing with parts over a hierarchy of kinds. One kind of node in a
tree, one kind of record in a store, one kind of stage in a pipeline, one kind of
tool. Variety lives in the data and the composition, not in the type lattice. A
hierarchy puts the variation in a place no query can reach.

## Design the notation after the facts exist

Implementing a language is far easier than designing one, which is why the notation
comes last. Write the concrete cases first, in whatever is at hand, until the
repeated shape is undeniable, and only then name it. A notation designed before the
facts fixes the vocabulary at the moment you knew the least.

When the shape is clear, prefer a declarative description the user can read over code
that only the author can read. Project policy on one screen beats policy spread
across a framework.

## Late binding, within limits

Bind late enough that behaviour can change without a rebuild: configuration as data,
dispatch on values, a registry that is a plain table. Bind early enough that the
binding is checkable: a table whose keys are enumerated beats a string looked up at
runtime, and both beat generating code from a string.

The test is whether a change is reviewable. Data the user can read and the system can
validate is late binding. Arbitrary code written at runtime by something that cannot
be reviewed is not late binding, it is an unbounded escape hatch, and it fails the
resource-control condition in `rules/40-virtualization.md`.

## The description is the source

The design document is maintained first and the code follows. It must be smaller
than the system and must say what the system guarantees, not how it is spelled.

Every module opens with a short statement of what it maps to what and what it
guarantees. That statement is the module's contract, and it is the one piece of prose
that earns its lines, because it is the thing a reader needs that the code cannot say.

The test of a description is regeneration: could this system be rebuilt from this
document, and would the rebuilt system pass the same tests? Where the answer is no,
the description is incomplete, and the gap is where the next bug will live.
