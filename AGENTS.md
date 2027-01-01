# AGENTS.md

A web app for curating the official **VTES** rulings: players draft **proposals**, an **approver**
approves one, and the change is serialised to YAML and pushed to `vtes-biased/vtes-rulings`, which is
the durable source of truth. FastAPI + Jinja on the read side, a JSON API and a Svelte editor island
on the write side. `CLAUDE.md` is a symlink to this file.

## Three lifespans

Every artifact has exactly one. Anything you cannot assign a lifespan to is noise: delete it.

- **Code** — permanent. Source of truth for *how*.
- **[`docs/`](docs/index.md)** — standing. Source of truth for *what is* and *what was decided*.
- **Task context** — ephemeral. Plans, findings, reasoning. Dies when the task completes. An in-flight
  board line may park its elaborated contract in `board/<slug>.md`; that file dies with the line.

There is no other tracker. No plan document, no TODO file, no in-chat checklist, and **no TODO
comments in code** — discovered work goes through `/intake` or gets done now. No memory outside the
repository (`autoMemoryEnabled` is off in `.claude/settings.json`).

Waiting items (on a date, person, external event, or live deploy) live in `WATCH.md` beside
`BOARD.md`, created only when needed.

## Start here

1. **[`docs/index.md`](docs/index.md)** — the map. Every page is reachable from it. Read the pages
   your task touches *before* the code. [`docs/principles.md`](docs/principles.md) is the standard
   both intake and review check against.
2. **[`BOARD.md`](BOARD.md)** — what must change, in priority order. The goal is zero; completion is
   deletion. Continue a line before opening a new one.

Context lives in `docs/`, asks live on the board. Never the other way round.

## The loops

- **`/intake`** — ingress. Nothing reaches the board unchallenged: conflict, completability, scope,
  doc-impact. Use it whenever new work arrives and is not being done right now.
- **`/ship`** — take the top line, do the work, land the **trinity** in one unit (code changed +
  doc-impact `docs/` pages updated + board line deleted), then spawn `reviewer` (docs-only changes
  skip `reviewer`). This is how substantive changes land here.
- **`/upkeep`** — every 20 shipped lines or monthly: docs lint, board/watch eviction, and
  retrospective from transcripts and `Friction:` trailers.
- **`/propose`** — weekly rulings curation: harvest and critically evaluate rulemonger feedback on
  open proposals on `rulings.krcg.org`, draft a thematic batch of 6–8 rulings through a
  fresh-context gatekeeper, and compact lessons into its bounded style guide.

Review is by a fresh-context agent that has not seen the implementation conversation. It is
constructive (*"Looks good."* is normal); both **blocking** and **advisory** findings are fixed in
the same change, escalating to the owner after two rounds of disagreement.

## Commands

`mise tasks` lists them. The ones you will use: `mise run test`, `mise run lint`, `mise run typecheck`,
`mise run serve`, `npm run build`. Details, prerequisites, env vars, CI and deploy are in
[`docs/operations.md`](docs/operations.md).

## Commits

Trunk-based: straight to `main`, fast-forward, no feature branches. Describe the change itself. A
`Fixes #N` line above the trailers only for a real **GitHub** issue. Record a `Friction: <short note>`
trailer on commits that met a second review round, an owner correction, a surprise, or an unexpected
check failure; `/upkeep` reads them.

## Right now

`rulings.krcg.org` runs **v1.6.0**, deployed 2026-08-30: the proposal diff says which targets are
groups and names the cards a group gained, lost or reprefixed — a new group's own members included.
[`docs/product.md`](docs/product.md) holds the state.
