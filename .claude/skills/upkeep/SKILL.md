---
name: upkeep
description: The maintenance loop — guard against rot across docs/, BOARD.md/WATCH.md, and the harness itself. Run every 20 shipped lines (the counter at the bottom of BOARD.md) or monthly, whichever comes first, and whenever docs feel out of step with the code.
---

# /upkeep — guard against rot

Three surfaces, in this order. Anything untouched for 20 cycles goes on trial. Use scripts or cheap
read-only helpers for sweeps and transcript reading so main context stays light; bring judgement to
the verdicts.

## 1. Docs & harness lint

Fan out readers over `docs/`, one page each, plus the code each page claims to describe, and the
harness files (`AGENTS.md`, `CLAUDE.md`, `.agents/`, `.claude/`). Report:

- **Contradictions** between pages or between `docs/` and harness files.
- **Stale claims** — a page says something the code no longer does. Check the specifics: named files,
  functions, env vars, commands, route names, table columns.
- **Orphans** — a page unreachable from `docs/index.md`, or reachable but cited by nothing and
  touched by nothing in 20 cycles. Eviction candidate.
- **Overgrown pages** — `product.md` and `principles.md` are meant to become broad summaries that
  defer depth to topic pages. A topic page earns existence only when the summary line pointing at it
  is much shorter than what it holds; if it isn't, fold it back.
- **Domain claims have no code to lint against.** Check their *sources* instead. An
  interview-sourced fact carries a date — flag anything over a year old for re-interview.

Fix what is unambiguous in place. Anything needing a decision goes through `/intake`.

## 2. Board & Watch eviction

Walk `BOARD.md` (and `WATCH.md`, if present) **oldest-first** — `git blame BOARD.md` knows line age.
Every line gets a verdict, no line skipped twice running:

- **do** — it is still right and it is next; move it up.
- **watch** — waiting on a date, person, external event, or live deploy; move to `WATCH.md` (when,
  what to check, what each outcome does).
- **promote** — it has no done-condition and never did; move the content to a `docs/` page, delete
  the line.
- **drop** — it stopped mattering. Delete it. **A drop that was a promise to a person is something to
  say, not just delete.**

The owner owns drops and reordering. Then ask the frame questions: are the ranking rules still true?
Is the board trending shorter? What should resurface?

## 3. Retrospective

The only way the harness changes. Mine recent session transcripts and git `Friction:` trailers
(`git log -n 40 --grep='^Friction:'`):

- **Question what is there first:** update or drop any rule in `docs/principles.md` (or skills,
  reviewer charter, hooks) whose reason no longer holds.
- **Propose rules from repeated friction:** first hit of a non-local trap → record in
  `docs/hazards.md`. Unaddressed friction seen **twice** → propose a short constraint without aging
  examples, plus a one-line reason.
- **Turn failing rules into hooks:** a written rule that failed **twice** and can be checked by a
  script → turn it into a hook and delete the prose copy.
- **Sync with the pattern:** re-read the upstream Dev Harness, LLM Docs, and LLM Board gists and
  propose adopting upstream changes that fit or pushing general local improvements upstream.

Put harness amendments through `/intake` like any other work.

Also compact the style guide in `.claude/skills/propose/SKILL.md` (Phase 3): keep at most 8 core
rules and 10 `Bad → Good (Why)` examples, folding in generalizable lessons from recent Discord
proposal reviews and evicting stale examples.

Then reset the counter: `<!-- cycles-since-upkeep: 0 -->` at the bottom of `BOARD.md`.
