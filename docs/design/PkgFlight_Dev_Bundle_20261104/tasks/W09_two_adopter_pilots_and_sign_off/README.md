# W09 — Two adopter pilots and sign-off

**Milestone:** M4  
**Exit purpose:** Use eprocesses first, then ExactCIs, with proof of unchanged scientific behavior.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W09-T01 — Discover `eprocesses` baseline and change budget](PF-W09-T01.md) | PF-W05-T03, PF-W08-T03 |
| 02 | [PF-W09-T02 — Qualify first `eprocesses` candidate](PF-W09-T02.md) | PF-W09-T01, PF-W07-T05 |
| 03 | [PF-W09-T03 — Discover ExactCIs current release/export baseline](PF-W09-T03.md) | PF-W09-T02 |
| 04 | [PF-W09-T04 — Qualify ExactCIs artifact without changing statistics](PF-W09-T04.md) | PF-W09-T03 |
| 05 | [PF-W09-T05 — Independent cross-pilot review and acceptance](PF-W09-T05.md) | PF-W09-T04, PF-W08-T05 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
