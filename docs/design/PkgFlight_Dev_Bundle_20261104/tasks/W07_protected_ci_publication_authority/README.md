# W07 — Protected CI publication authority

**Milestone:** M3  
**Exit purpose:** Separate tests/build from OIDC publication; require human approval and reconcile PyPI.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W07-T01 — PR/source CI with least-privilege permissions](PF-W07-T01.md) | PF-W03-T05 |
| 02 | [PF-W07-T02 — Release candidate build workflow and immutable storage](PF-W07-T02.md) | PF-W07-T01, PF-W04-T04, PF-W05-T03 |
| 03 | [PF-W07-T03 — Separate TestPyPI OIDC workflow](PF-W07-T03.md) | PF-W07-T02, PF-W06-T02 |
| 04 | [PF-W07-T04 — Protected PyPI production promotion workflow](PF-W07-T04.md) | PF-W07-T03, PF-W06-T04 |
| 05 | [PF-W07-T05 — PyPI readback reconciliation and publication receipts](PF-W07-T05.md) | PF-W07-T04 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
