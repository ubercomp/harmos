---
name: harmos-shrink
description: Collapse duplication or get back under the line budget. Use when harmos check reports clones or a budget overrun, or when the system feels too large to hold. Names the missing concept rather than deleting text.
summary: clones reported, or over budget
---
# Shrink

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

Hitting the budget is the signal to redesign. Raising the number is the last resort
and needs a commit that says what was tried. See `rules/30-budget.md`.

## For a clone group

The check printed the shared shape and an excerpt. That output is the input here.

1. **Read the shape.** The skeleton is the structure the copies share with
   identifiers removed. It is the shape of the concept that is missing.

2. **Name the concept.** One word or two, in the project's vocabulary from
   `docs/DESIGN.md`. If no name fits, the duplication is telling you the vocabulary
   is incomplete. Add the word, deliberately.

3. **Apply the necessity test** from `rules/45-layer-order.md`. Extracting is right
   when leaving the copies forces nonlocal edits later: the same change would have to
   be made in several places. If the copies will genuinely diverge, they are not
   duplication: propose the sentence `harmos: allow clones because <reason>` and
   write it above the definition only when the user says so, with their reason.

4. **Write it once.** Prefer a plain function over a class, a value over a flag, a
   table over a branch. Do not introduce a base class, a plugin point, or a generic
   parameter to hold two cases. Two cases want a function.

5. **Re-run `harmos clones`.** Confirm the group is gone and no new one appeared. An
   abstraction that creates two new near-copies at the call sites was the wrong cut.

## For a budget overrun

In order of leverage. Each step is strictly better than the one after it.

1. **Name the concept several places are circling.** The highest-leverage move and
   usually the one available. `harmos clones` is the map; run it first even when it
   passes, with a lower `min_nodes`, to see what is nearly duplicated.
2. **Delete a feature.** Ask which one. The answer is frequently "none of them, but
   that one is unfinished", and unfinished features cost full price.
3. **Remove a layer.** Apply `rules/40-virtualization.md`: a layer that does not
   trap its sensitive operations, or that sits in the hot path, was not earning its
   lines. A layer whose absence would require only local changes is not needed at all.
4. **Replace framework scaffolding with the few lines you use.** Generated clients,
   adapters, and configuration layers are where the count hides. Count what the
   dependency does for you against what calling it directly would cost.
5. **Reach for a weaker layer.** Shared mutable state usually costs more lines than
   passing a value, because every reader has to be taught about time.
6. **Only then raise the number**, in a commit that lists what was tried.

## Do not

- Split one file into three. The count is lines, not files.
- Move code into `vendor/`, `generated/`, or an excluded path.
- Delete comments to improve the ratio. The ratio is against lines of meaning, so
  deleting code is what moves it; deleting a good comment makes the system worse.
- Weaken a test so it keeps passing on code you just changed.

Each of those satisfies the check and defeats its purpose, which is the failure mode
`rules/70-feedback.md` predicts.
