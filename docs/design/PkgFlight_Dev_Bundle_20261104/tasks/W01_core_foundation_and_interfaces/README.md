# W01 — Core foundation and interfaces

**Milestone:** M1  
**Exit purpose:** Create installable minimal package, immutable data contracts, CLI shell and test harness.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W01-T01 — Build minimal installable product skeleton](PF-W01-T01.md) | PF-W00-T03 |
| 02 | [PF-W01-T02 — Implement immutable domain types and errors](PF-W01-T02.md) | PF-W01-T01 |
| 03 | [PF-W01-T03 — Implement thin CLI router and stable exit codes](PF-W01-T03.md) | PF-W01-T02 |
| 04 | [PF-W01-T04 — Establish CI, fixtures and independent goldens](PF-W01-T04.md) | PF-W01-T03 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
