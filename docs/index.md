# Docs — the map

Source of truth for *what is* and *what was decided*. Code is the source of truth for *how*.
Plans, findings and reasoning journeys do not live here — they die with their task.

## Product

- [product.md](product.md) — scope and capabilities; what the site does and deliberately does not.
- [proposals.md](proposals.md) — the proposal overlay model, the edit lifecycle, approval.
- [auth.md](auth.md) — archon OAuth2 login, the `users` row, approver roles.
- [design.md](design.md) — the approved visual direction, its exclusions, and the type roles.
- [operations.md](operations.md) — local dev, the test harness, CI and release.
- [deploy.md](deploy.md) — gravelines: the ansible play, the secrets, the operator runbook.

## Principles

- [principles.md](principles.md) — the paradigms chosen by the owner: data, edit UX, code, testing,
  dependencies, commits. Intake and review check against this page.

## Domain

- [rulings-format.md](rulings-format.md) — the `vtes-rulings` YAML format: keys, tokens, symbols,
  references, reminders, overrides.
- [vtes-ecosystem.md](vtes-ecosystem.md) — VTES, VEKN, archon, krcg and the repositories around us;
  who owns which fact.

## The board

[`../BOARD.md`](../BOARD.md) holds what must change. Nothing in `docs/` is an ask; nothing on the
board is context.
