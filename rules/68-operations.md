---
summary: one command runs it, its events are facts, every call has a deadline, an alert closes on a person
---
# Operations

Sources: Armstrong 2003, Hamilton 2007, the SRE book 2016, Nygard 2018. See
`PRINCIPLES.md` §3. The system in production is the same system, and the rules that
made it holdable are the ones that make it runnable: the error kernel says what must
not fail, the log of facts says what happened, and the supervisor says what restarts.

## Runnable

One command runs it from a clean clone, and the README says which. Configuration
arrives as data, a file or the environment, named in `docs/DESIGN.md`; nothing depends
on what happens to be installed or set in the shell that started it. Startup is
idempotent and shutdown drains, so a process killed and restarted at any instant comes
back to a known state. That is `rules/60-supervision.md` made true for the operator as
well as for the supervisor.

## Observable by its own facts

A long-lived process emits structured events, and they are facts in the sense of
`rules/67-log-and-view.md`: what happened, to which entity, when, in which transaction.
The log that runs the system is the log read when it misbehaves, so there is one log,
not an application log beside a debug log beside an audit log. Beside the events, the
few numbers the error kernel needs: rate, errors, latency and saturation for each part
that may fail, and a health answer that says whether the part can do its work rather
than whether its process exists.

## Alerts close on a person

An alert is a feedback loop under `rules/70-feedback.md`, and it lands on someone who
can act now. Raise it on what the user suffers, errors and latency at the edge, not on
a cause someone guessed; a cause makes a dashboard panel, not a page. An alert nobody
has acted on in a week is deleted, since it has become a measure of effort.

## Limits

Every queue is bounded, every call has a deadline, every retry has a budget, and load
beyond the limit is refused rather than buffered. A buffer that absorbs the problem is
the weak lever of `rules/70-feedback.md`, and an unbounded one is a slow crash. Under
`rules/65-distribution.md` a deadline is the assumption that turns a silent partner into
a failed one, so the deadline is written where the call is made, and at scale the slow
one percent is reached on every request, so a system that waits for its slowest part is
as slow as that part.

## Upgradable

Two adjacent versions read each other's facts and messages, long enough to roll
forward and back. State lives in storage that outlives the process. A change to the
shape of a fact is a new attribute, not a rewrite of the old one, which is the
append-only rule of `rules/67-log-and-view.md` at the version boundary.

## The runbook is the failure review

For each supervised thing: who notices it died, what restarts it, what to do when it
keeps dying, and which reduced service runs meanwhile. That table is the output of the
failure review, and it is the runbook. It lives beside `docs/DESIGN.md` and is no
longer than the list of long-lived things.
