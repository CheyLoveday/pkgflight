# W00 — Recovery and authority freeze

**Milestone:** M0  
**Exit purpose:** Recover the real source; reconcile design against facts before any modification.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W00-T01 — Locate and freeze actual PkgFlight authority](PF-W00-T01.md) | none |
| 02 | [PF-W00-T02 — Reconcile original specification against baseline](PF-W00-T02.md) | PF-W00-T01 |
| 03 | [PF-W00-T03 — Freeze release authority, scopes and implementation contract](PF-W00-T03.md) | PF-W00-T02 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
