---
summary: anything repeated is generated from one source, and the generator is idempotent
---
# Generated content

Anything that appears in more than one place is **derived from one source**, never
retyped. If adding one thing means editing several files to keep them in step, that
is a nonlocal edit, and `rules/45-layer-order.md` says a nonlocal edit means a
concept is missing. Here the missing concept is the generator.

## The rule

- **One source of truth per fact.** Pick where the fact lives, and make every other
  appearance derived from it.
- **A derived region is marked, not trusted.** Delimit it so a reader and a tool can
  both see it is generated and must not be hand-edited.
- **The generator is declarative.** The spec says which files feed the region and how
  each renders, in `harmos.toml`, on one screen. A generator that needs its own program
  per region is a second place to maintain.
- **The generator is idempotent.** Running it twice produces the same bytes.
  Generation is a pure function of its sources and its spec, so it has a fixed point
  and the second run is a no-op. If it is not idempotent it cannot be a check.
- **The check runs before the commit and does not write.** `harmos check` compares what
  the generator would produce against what is on disk and fails on drift.
  `harmos generate --write` is the fix. A gate that silently rewrites your tree is a gate
  you cannot reason about. The formatter the policy declares is the one step that
  writes, and the format step names every file it changed, staged or not.

## What this covers

Indexes, tables of contents, rule and skill listings, command registries, exported
symbol lists, supported-language tables, option documentation, error-code tables,
client code for a schema, fixture matrices. Any list whose members already exist as
files or declarations somewhere.

It also covers the degenerate case worth naming: **a cross-reference is derived too.**
A link to `rules/30-budget.md` is a claim that the file exists. Renaming a file
without updating every reference is the same drift in miniature, which is why
references are checked rather than trusted.

## Doing it

1. Decide where the fact lives. Usually the thing itself: a rule file owns its own
   summary, a skill owns its own description, a command owns its own help text.
2. Put it in frontmatter or a declaration the generator can read, rather than in prose
   it would have to parse.
3. Mark the region in the file that consumes it.
4. Add the spec to `harmos.toml`.
5. Run the generator, stage the result, and confirm a second run changes nothing.

## What is not covered

A digest written for a different audience is not a duplicate. `rules/00-core.md`
states each rule as a bare imperative for an agent reading it every session; the rule
file states the reasoning and the procedure for someone acting on it. Same subject,
different content, both hand-written. The test is whether one can be *computed* from
the other. If it can, generate it. If it cannot, it is a separate piece of writing and
the cost of keeping both current is real and accepted.

Prose is the common case of not covered. Do not generate explanation.
