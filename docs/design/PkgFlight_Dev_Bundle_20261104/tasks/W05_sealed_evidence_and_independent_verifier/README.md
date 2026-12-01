# W05 — Sealed evidence and independent verifier

**Milestone:** M2  
**Exit purpose:** Create canonical candidate subjects, check digests independently and refuse tamper.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W05-T01 — Strict canonical JSON and schema reader](PF-W05-T01.md) | PF-W03-T05, PF-W04-T04 |
| 02 | [PF-W05-T02 — Sealed candidate manifest and SHA binding](PF-W05-T02.md) | PF-W05-T01 |
| 03 | [PF-W05-T03 — Independent offline verifier with tamper suite](PF-W05-T03.md) | PF-W05-T02 |
| 04 | [PF-W05-T04 — Append-only receipts and lifecycle evidence reducer](PF-W05-T04.md) | PF-W05-T03 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
