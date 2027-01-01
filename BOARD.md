# Board

What must change. The goal is zero. **Completion is deletion** — no closed state, no archive; git
history is the record. Context lives in [`docs/`](docs/index.md), never here: a line that cannot be
completed is documentation, and belongs on a `docs/` page instead.

**Order is priority**, and priority is decided by these rules, top down:

1. **Blocks someone else** — another person, another repo, another line.
2. **User-visible breakage.**
3. **User-visible feature.**
4. **Internal cleanup.**

Ties break to the smaller line. No waiting state: items waiting on a date, person, or external event
belong in `WATCH.md` (when, what to check, what each outcome does).

---

<!-- cycles-since-upkeep: 13 -->
