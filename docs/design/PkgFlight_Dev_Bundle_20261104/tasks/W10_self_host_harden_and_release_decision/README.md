# W10 — Self-host, harden and release decision

**Milestone:** M5  
**Exit purpose:** Qualify PkgFlight itself and freeze external product claims after security review.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W10-T01 — PkgFlight self-hosted qualification](PF-W10-T01.md) | PF-W09-T05 |
| 02 | [PF-W10-T02 — Documentation, support matrix and operational freeze](PF-W10-T02.md) | PF-W10-T01 |
| 03 | [PF-W10-T03 — Threat-model retest and protected v1 release decision](PF-W10-T03.md) | PF-W10-T02 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
