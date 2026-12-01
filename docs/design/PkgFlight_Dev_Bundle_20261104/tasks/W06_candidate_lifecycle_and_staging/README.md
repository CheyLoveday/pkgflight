# W06 — Candidate lifecycle and staging

**Milestone:** M3  
**Exit purpose:** Track legal transitions and verify real staging with exact bytes.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W06-T01 — Candidate command and immutable lifecycle checkpoint](PF-W06-T01.md) | PF-W05-T04 |
| 02 | [PF-W06-T02 — TestPyPI publisher adapter contract and mock](PF-W06-T02.md) | PF-W06-T01 |
| 03 | [PF-W06-T03 — Staged registry readback and exact digest verification](PF-W06-T03.md) | PF-W06-T02 |
| 04 | [PF-W06-T04 — Sealed candidate handoff and approval request](PF-W06-T04.md) | PF-W06-T03 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
