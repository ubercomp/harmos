---
summary: artifacts are standalone exposition; the order of discovery belongs in history
---
<!-- harmos: allow exposition because the rule quotes the words it forbids -->
# Exposition

Every artifact is written as if read at a single moment, by a reader who was not
present, in an order chosen to teach. **The logic of teaching, not the logic of
discovery.**

The order in which something was found out is almost never the order in which it
should be presented. Discovery is backtracking, false starts, and the thing you only
understood on the third attempt. Exposition starts from what the reader needs first
and arrives where the author already stands. Writing down the first is lazy and makes
the reader repeat your search.

This applies to code, comments, documentation, design documents, READMEs, rules,
error messages, and anything else that ships.

## Standalone

An artifact may not depend on anything the reader cannot see:

- No reference to a conversation, a session, a prompt, a ticket thread, or a prior
  attempt.
- No "as discussed", "as mentioned above" pointing outside the document, "per our
  earlier decision", "revisited", "see the old version".
- No "now", "currently", "recently", "new", "updated", "legacy", "temporary". Each one
  is relative to a moment the reader does not share and is wrong soon after writing.
- No first-person narration of the work: "we tried", "we changed", "I decided to",
  "this was originally", "it turned out that".
- No apology, hedging about completeness, or notes to self.

Write the present tense of a thing that simply is. If a decision needs justifying,
state the justification, not the journey to it.

## The logic of teaching

- Lead with what the thing is and what it is for.
- Introduce a concept before using it. If that forces a forward reference, reorder.
- Give the rule, then the reason, then the exception. Not the exception first.
- Prefer the shortest path a competent reader can follow, even where that is the
  reverse of how it was built.
- Make it readable aloud. An artifact is a presentation to peers who were not in the
  room, and that is the standard: a symposium, not a lab notebook.

## Where discovery goes

It is not discarded. It is recorded in exactly one of these, and nowhere else:

| what | where |
|---|---|
| why this change, at this point | the commit message |
| what changed between releases | `CHANGELOG.md` |
| why this design was chosen over the alternatives, and what was rejected | a decision record under `docs/decisions/` |
| measurements, dead ends, things tried | a notebook, a scratch file, an issue, outside the artifact |
| who and when | the version control metadata, which is accurate and free |

A decision record is the one place where discovery order is the correct order, because
the alternatives considered are the content. Keep it dated, keep it immutable, and
never update it; supersede it with a new one.

The commit history is the authoritative account of how the system came to be. That is
precisely why the artifact does not need to carry it, and why carrying it is
duplication: see `rules/30-budget.md` on comments that narrate history, and
`rules/10-commit.md` on what belongs in a commit message.

## The test

Delete the context. Hand the file to a competent stranger. If they have to ask "what
was it before?", "who is we?", "when is now?", or "what was discussed?", the file is
not standalone and must be rewritten rather than annotated.
