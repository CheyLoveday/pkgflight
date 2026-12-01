# W04 — Build and installed artifacts

**Milestone:** M2  
**Exit purpose:** Produce and inspect actual wheel/sdist once, test clean installed behavior.

## In-wave work order

| Order | Ticket | Dependencies |
|---|---|---|
| 01 | [PF-W04-T01 — Isolated one-time sdist/wheel build](PF-W04-T01.md) | PF-W03-T02, PF-W03-T03, PF-W03-T04 |
| 02 | [PF-W04-T02 — Archive and path safety verifier G07](PF-W04-T02.md) | PF-W04-T01, PF-W02-T02 |
| 03 | [PF-W04-T03 — Distribution metadata and version reconciliation](PF-W04-T03.md) | PF-W04-T01, PF-W03-T02 |
| 04 | [PF-W04-T04 — Clean wheel and sdist installation gates](PF-W04-T04.md) | PF-W04-T02, PF-W04-T03 |
| 05 | [PF-W04-T05 — Rebuild comparison and environment qualification](PF-W04-T05.md) | PF-W04-T04 |

## Wave completion checklist

- [ ] Every task ticket is implemented, independently tested and reviewed at a recorded source SHA.
- [ ] All task-specific negative and boundary cases have actual failing mutations and no unexplained skips.
- [ ] Required gate IDs and schemas introduced in this wave have matching executable evidence.
- [ ] Previous wave evidence remains valid (or its invalidation is explicitly reconciled).
- [ ] `task_index.json` is updated by the implementation team with actual completion metadata in their repository; this archived design baseline is not silently overwritten.
- [ ] Remaining unknowns are stated; no external publish, merge or adopter migration authority inferred.

## Execution caution

For W00, historical repository and publication references are unverified until recovered. For W06–W07, live-index operations require explicit scope and approval. For W09, adopter source and scientific test baselines are unique to each repository. A wave is not done merely because all Markdown checkboxes have been ticked; link executable command/evidence receipts.
