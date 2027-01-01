---
name: ship
description: Execute a board line end to end — pick it, do the work, land the trinity (code + docs + board line deleted), then spawn the reviewer on non-docs changes. Use to start or continue work on anything tracked in BOARD.md, and as the default way substantive changes land in this repo.
---

# /ship — execute one line

Arguments, if any, name the line. Otherwise take the **top** line of `BOARD.md`.

## 1. Claim

Read `BOARD.md` and `docs/index.md`. If another agent is working `main`, note which line it claimed
and stay off its files where you can. Announce the line you are taking.

If the line names a `board/<slug>.md`, read it: it holds the elaborated contract — scope, hazards,
plan — and it is where any working notes belong for the duration.

**Mid-task resume or compaction:** re-read the board line, its `board/<slug>.md` if any, and the
touched `docs/` pages before continuing.

## 2. Do the work

Read the `docs/` pages the line touches before the code. Fan out explorer subagents freely — reading
is cheap, and the board is what must stay short, not the investigation.

**Scope grows in place.** When exploration reveals adjacent necessary work that shares the
abstraction, do it inside this task. Only genuinely separable discoveries go back through `/intake`.
Never leave the board longer than you found it, minus the line you completed.

Hold to `docs/principles.md` while you write: tight and local, no TODOs, comments only for traps,
mocks banned, tests at the boundary.

## 3. Land the trinity

One unit of work is **one landing**, all three parts together:

1. **Code** changed and green — `mise run lint`, `mise run typecheck`, `mise run test`, and
   `npm run build` if the frontend moved.
2. **Docs** — every page named in the line's doc-impact updated, or the absence justified in a
   sentence. A pivot is an edit: the docs never keep a deprecated fact, git keeps the history. If
   the work changed a standing decision, the decision line changes here, with one line of rationale
   only when the rejected alternative is attractive enough that someone would plausibly redo it.
3. **Board** — delete the line. Delete its `board/<slug>.md` too, unless another line still points at
   it. Completion is deletion; there is no done section.

Then commit to `main` (trunk-based, no feature branch). Describe the change itself; `Fixes #N` only
for a real GitHub issue. Add a `Friction: <short note>` trailer whenever the task hit a second review
round, an owner correction or pivot, a surprise, or an unexpected check failure.

## 4. Review

**Docs-only changes skip `reviewer`.** Otherwise, spawn the `reviewer` subagent on the strongest
model. It has not seen this conversation, and must not: give it the commit range or diff, the board
line text you just deleted, and nothing else — it reads `docs/` and the code itself.

- **Every finding — blocking or advisory — is fixed in this task**, then re-run `reviewer` on the
  whole range. Expect first-round scope growth — the reviewer may require the refactoring or deletion
  *now* rather than as a follow-up line, and that is its job. If a finding is wrong, argue why in
  round 2 rather than skipping silently.
- After **two** rounds of disagreement, stop and escalate the disagreement to the owner, compressed
  to its inflexion point. Do not go to three.

"Looks good." is a valid and common verdict.

## 5. Report

Tell the owner: the line, what landed, which `docs/` pages moved, the commit (including any
`Friction:` trailer), and each review finding with what was done about it.
Then bump the counter in `BOARD.md` — `<!-- cycles-since-upkeep: N -->` — by one. At 20, or a month
after the last `/upkeep`, run `/upkeep`.
