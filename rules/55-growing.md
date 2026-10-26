---
summary: a concept is defined at its first appearance, in terms already given, and is then first-class
---
# Growing the vocabulary

Source: Steele, *Growing a Language*, OOPSLA 1998, `docs/sources.toml` entry
`steele-1998-growing`. He gave that talk using only words
he had already defined in it, starting from one-syllable primitives. The constraint
produced the argument: a language must be grown by the people who use it, so the
designer's job is to supply the means of adding to it rather than everything anyone
might want.

Four rules follow, and they apply to a codebase as much as to a language.

## The first encounter is the definition

The first place a concept appears is where it is defined. Not a forward reference,
not a glossary at the back, not "explained below". A reader meets the word and the
word is explained, once, there.

Everything after that is use. A concept re-explained at its second appearance has two
definitions, and two definitions drift exactly as two copies of code drift. This is
`rules/30-budget.md` applied to meaning rather than to lines.

If the definition cannot come first, the order is wrong. Reorder the artifact, which
is the discipline in `rules/15-exposition.md`.

## Define in terms of what the reader already has

A definition may use only concepts already given. That is the whole constraint of
Steele's talk, and it is a real test: if defining a concept requires one the reader
does not yet have, either that one comes first or the vocabulary is in the wrong
order.

Checkable property: order the concepts so that each definition mentions only earlier
ones. If no such order exists there is a cycle, and a cycle means two concepts are
one concept, or one of them is misnamed.

Jargon is the failure here. A term borrowed from a neighbouring field, used without
definition, is a forward reference to something outside the document.

## Once defined, it is primitive

A concept the project added must be usable exactly as a built-in one. If the
vocabulary says the system has Sessions, there is a thing called a Session that other
code receives, passes and composes. Not a convention, not a naming scheme, not a
dictionary with documented keys, not a comment saying which strings are session ids.

A concept you cannot pass to a function is not a concept, it is a habit. The test is
whether a reader can use it without knowing how it is represented, and whether you
could change the representation without touching the callers.

This is the architectural half of Steele's claim: user-defined things must not be
second-class, because a language whose extensions are weaker than its primitives
stops growing at the designer's imagination.

## Supply the means of addition, not the additions

Prefer giving the project a way to add a case over enumerating the cases. One kind of
thing with named parts, a table that can gain a row, a notation that can gain a word.
See `rules/50-late-binding.md`.

The restraint matters as much as the mechanism: a means of addition is justified by
the same test as any other concept in `rules/45-layer-order.md`. If adding a case is
already a local edit, the project does not need an extension point, and building one
is accretion with good intentions.

Steele's own warning is the balance. A language delivered complete cannot grow. A
language delivered empty is not yet useful. The target is a small set of primitives
plus the means to define more, each definition in terms of what came before.
