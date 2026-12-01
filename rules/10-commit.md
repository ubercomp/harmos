---
summary: commit early, never without asking, never broken, no machine in the history
---
# Commits

Commit early, commit often. Never commit without asking. Never commit broken code.

## The three are one rule

The commit is the only loop that runs unconditionally, so it is where every check
belongs. Frequent commits make each diff reviewable and each failure cheap to undo.
Asking first keeps ratification with the user. A broken commit destroys the value of
both: it makes `git bisect` lie and makes going back land somewhere that does not run.

## Procedure

1. Work in small steps that each leave the tree green.
2. When a step is done, run the checks yourself rather than discovering failures in
   the hook. `harmos check` is the same gate the hook runs.
3. Propose the commit: show the staged diff summary and the message you intend.
4. Wait for the user. Then commit.

Never `git commit --no-verify`. Never `git add -A` without having read what it
stages. Never push unless asked.

## Branching

If the current branch is the default branch and the change is more than a trivial
fix, create a branch first. A pull request is published work: do not open one without
being asked.

## Messages

State what changed and why in the imperative. One subject line under 72 characters.
Body only when the why is not obvious from the diff. Do not reference sessions,
conversations, prior attempts, or the process that produced the change. The history
is read by people who were not there.

## No machine appears in the history

Commits are by humans and for humans, or at least written as if they were. Nothing in
the repository's history may refer to the tool that produced a change.

Specifically forbidden, in the subject, the body, any trailer, and in pull request
descriptions:

- `Co-Authored-By` naming a model, an assistant, or a tool.
- "Generated with", "written by", "with the help of", or any tool or model name.
- Links to a session, a transcript, a prompt, or a chat.
- Emoji or boilerplate that marks the commit as machine-produced.

The same applies to code comments, documentation, and configuration. See
`rules/30-budget.md` on comments that narrate history.

This is not modesty. A commit message is read years later by someone deciding whether
a change was intentional and what it was for. The identity of the typing mechanism
tells them nothing, dates the artefact, and displaces the information they needed.
Authorship rests with the person who ratified the commit, which is what ratification
means.

If a tool adds such a trailer by default, remove it before proposing the commit. The
`commit-msg` hook refuses it, and a subject over 72 characters, by running
`harmos message` on the message git hands it.

## Where the project requires disclosure

A project's own policy on disclosing the tools used outranks this rule. When it requires
a trailer, the trailer's name goes under `message.disclosure` in `harmos.toml`, in a
commit that names the policy, and the tool is named on that trailer, in the form the
policy gives, and nowhere else. The rest of this rule stands: no credit in the prose, no
session link, no marker.
