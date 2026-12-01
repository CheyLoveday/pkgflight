# W03 — Deterministic gates and reporting

**Milestone:** M1  
**Exit purpose:** Execute approved source gates, aggregate fail-closed results and report.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W03-T01 — Deterministic gate registry and reducer](PF-W03-T01.md) | PF-W02-T03, PF-W01-T02 |
| 02 | [PF-W03-T02 — Source gates G01–G03 and version/tag consistency](PF-W03-T02.md) | PF-W03-T01, PF-W02-T01 |
| 03 | [PF-W03-T03 — Approved subprocess runner for G04](PF-W03-T03.md) | PF-W03-T01, PF-W01-T03 |
| 04 | [PF-W03-T04 — Policy profiles and gate command dependencies](PF-W03-T04.md) | PF-W03-T01, PF-W03-T03 |
| 05 | [PF-W03-T05 — Stable machine-readable run report](PF-W03-T05.md) | PF-W03-T01, PF-W02-T04 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
