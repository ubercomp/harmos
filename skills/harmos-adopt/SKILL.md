---
name: harmos-adopt
description: Bring an existing system under the rules. Use on a codebase built without the gate. Measures it with harmos survey, puts the gate in at a baseline that only ratchets down, writes the guide and reads it as a stranger, names the duplication and the dependencies that do not pull their weight, and produces a dated plan.
summary: an existing system, built without the gate
---
# Adopt

Rule files referenced below are in this bundle under `rules/`. `harmos where` prints
the bundle root if you need an absolute path.

An existing system is adopted in the order a new one is built, with one difference:
the gate goes in at the system's current size and ratchets down, because a gate the
system cannot pass is a gate nobody runs. See `rules/20-bootstrap.md`. Nothing is
rewritten in this pass. It measures, names and plans.

## 1. Choose where the artifacts live

In the tree, or in stealth when the tree is not yours to add files to. Stealth is
`harmos hide`; everything below is the same either way.

## 2. Measure before touching

```
harmos survey
```

Record the whole output. It is the baseline and it goes into the plan verbatim: lines
by language and by directory, the comment ratio and the spurious count, clone groups
at the default threshold and at half of it, the import graph with its cycles, orphans
and the files most depended on, each declared dependency with its import sites, and
the reading order the graph proposes.

## 3. Put the gate in at the baseline

First declare what nobody here wrote by hand: measurements, fixtures and vendored code
under `paths.data`, generated code under `paths.generated`. Each is an amendment with the
reason in the commit, and the survey is run again, because a baseline that counts a
benchmark's JSON is not a baseline. Then copy the policy template and set three
thresholds to what the survey now prints: `budget.lines`, `comments.max_spurious`,
`clones.max_groups`. Each is an amendment, so the commit says "adoption baseline" and
the date. From here no commit may raise any of them, and the plan says when each returns
to the default. `harmos check` must pass on the untouched system before anything else
changes; if it does not, the baseline is wrong, not the system.

## 4. Write the guide and read it as a stranger

Start from the reading order the survey proposes and write one line per file: what it
is for and what it guarantees. Then read the guide top to bottom and mark every
confusion:

| mark | what it means |
|---|---|
| a line you could not write | the file's name says nothing about what it is for |
| a forward reference | a later file was needed to explain an earlier one |
| a cycle | two files that each need the other, which `rules/55-growing.md` says are one concept or a misnamed one |
| an orphan | a file nothing reads, which is dead or an entry point nobody named |

The number of marks is the measure of how confused the system is. It goes in the plan,
and every later commit should lower it. The survey proposes an order; it does not know
what the files are for, so the reading is the work.

## 5. Name the duplication

From the clone groups, largest first, name the concept each group is circling, in one
or two words. Where no name comes, that is the finding. Do not collapse anything here;
`harmos-shrink` does that, one group per commit, later.

## 6. Weigh the dependencies

For each declared dependency: its import sites, what is used from it, and what calling
it directly or inlining it would cost in lines. One file and a handful of symbols means
it does not pull its weight; one file that is the whole seam, like a parser behind
one module, is the opposite, so the count is where to look and not the verdict. A dependency the survey could not match to an import is
either named differently in code or unused; confirm by hand before calling it either.

## 7. Write the plan

The plan lives outside the repository, with whatever notes the user keeps, since it is
discovery and not description; the commit that sets the baseline carries the numbers. It
holds the baseline, the marks from the reading, the clone groups with their
names, the dependency verdicts, and the moves in this order, each with what it buys in
lines or marks and which threshold it lets ratchet:

1. The gate at the baseline.
2. The guide, with the marks resolved that only need a line of prose.
3. The three largest clone groups, named and collapsed.
4. The dependencies that do not pull their weight.
5. The concepts, into `docs/DESIGN.md` through `harmos-describe`.
6. Each threshold back to its default, as the moves above make room.

Every move is one or two commits that leave the gate green.

## Do not

- Rewrite anything in this pass.
- Set a threshold below the baseline to look good, or above it later.
- Skip the stranger's reading because the survey printed an order.

## Output

The plan, and three numbers that every later commit should move: lines of
meaning against the default, marks in the guide, and clone groups at the default.
