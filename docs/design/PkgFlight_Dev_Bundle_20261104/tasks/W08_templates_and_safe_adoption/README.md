# W08 — Templates and safe adoption

**Milestone:** M4  
**Exit purpose:** Generate/update project structures with version pinning and reviewed diffs.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W08-T01 — Version-pinned Copier template baseline](PF-W08-T01.md) | PF-W02-T03 |
| 02 | [PF-W08-T02 — Safe `init` diff/plan with explicit apply](PF-W08-T02.md) | PF-W08-T01 |
| 03 | [PF-W08-T03 — Non-destructive existing-repo adoption planner](PF-W08-T03.md) | PF-W08-T02, PF-W02-T04 |
| 04 | [PF-W08-T04 — Template sync and drift reporting](PF-W08-T04.md) | PF-W08-T03 |
| 05 | [PF-W08-T05 — Template and adoption mutation assurance](PF-W08-T05.md) | PF-W08-T04 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
