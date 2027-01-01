---
name: intake
description: The ingress loop — challenge an incoming request, idea or discovery before it reaches BOARD.md or WATCH.md. Use whenever new work arrives (a user ask, a bug report, something found mid-task) and it is not going to be done right now. Also use when tempted to write a TODO, a plan document or a follow-up ticket.
---

# /intake — guard coherence

No work reaches the board unchallenged. Ingress **proposes**; the owner accepts. Refusing a line is
far cheaper than evicting one later.

Read `docs/index.md` and `BOARD.md` (and `WATCH.md` if present) first. Then, for each incoming item,
answer four questions out loud, briefly:

## 1. Conflict

Does it contradict a decision in `docs/principles.md` or a fact on a `docs/` page? Does it duplicate
a line already on `BOARD.md` or `WATCH.md`?

- Contradicts a decision → **surface it as a decision to overturn**, not as a task. Changing a
  decision is valid work; silently violating one is not. Say which page and which line.
- Duplicates a line → say so and stop. Sharpen the existing line if the new information improves it.

## 2. Completability

Can you state a done-condition, machine-verifiable where possible ("`mise run test` green", "the
endpoint returns 404", "`count(*)` is 0")?

- No done-condition → **it is not a line, it is documentation.** Put it on the right `docs/` page
  and say which. "Keep an eye on X" is always this.
- Waiting on a date, person, or external event is not actionable now → goes to `WATCH.md` beside
  `BOARD.md` (when, what to check, what each outcome does), never `BOARD.md`.

## 3. Scope

Split **only on real abstraction boundaries**, so an agent can hold each part in context. Never split
to defer, and never split into a hierarchy — a hierarchy is a plan, and plans are pages.

If the item is small enough to do now and nothing is in flight, the right answer is often "do it
now", not "add a line".

## 4. Doc-impact

Name the `docs/` pages the work will change, or state "none" with a reason. `reviewer` checks this.
An item whose doc-impact is "a new page" is usually a decision to make first.

## Then

Deliver a self-contained proposal in chat: the ask, what the challenges found, the proposed position
per the ranking rules at the top of `BOARD.md` (or `WATCH.md` if waiting), and the verbatim line —
then end the message before writing. On acceptance, insert it at that position. One line, however
long, pointing at whatever holds the background.

Bulky context for an in-flight line goes in `board/<slug>.md` and is deleted with the line. Do not
create one for a line you are not about to ship.
