# Wave execution programme

Dependencies are a **DAG**, not a parallel invitation to merge higher waves early. Complete named preceding tasks first; internal parallel work may occur only on disjoint independent paths and merges must respect dependency edges.

| Wave | Purpose | Entry / exit gate | Tasks |
|---|---|---|---|
| W00 | Recovery and authority freeze — Recover the real source; reconcile design against facts before any modification. | Project discovery → M0 evidence | 3 |
| W01 | Core foundation and interfaces — Create installable minimal package, immutable data contracts, CLI shell and test harness. | Prior wave W00 confirmed → M1 evidence | 4 |
| W02 | Static inspection and configuration — Safely parse project facts without importing or executing source. | Prior wave W01 confirmed → M1 evidence | 4 |
| W03 | Deterministic gates and reporting — Execute approved source gates, aggregate fail-closed results and report. | Prior wave W02 confirmed → M1 evidence | 5 |
| W04 | Build and installed artifacts — Produce and inspect actual wheel/sdist once, test clean installed behavior. | Prior wave W03 confirmed → M2 evidence | 5 |
| W05 | Sealed evidence and independent verifier — Create canonical candidate subjects, check digests independently and refuse tamper. | Prior wave W04 confirmed → M2 evidence | 4 |
| W06 | Candidate lifecycle and staging — Track legal transitions and verify real staging with exact bytes. | Prior wave W05 confirmed → M3 evidence | 4 |
| W07 | Protected CI publication authority — Separate tests/build from OIDC publication; require human approval and reconcile PyPI. | Prior wave W06 confirmed → M3 evidence | 5 |
| W08 | Templates and safe adoption — Generate/update project structures with version pinning and reviewed diffs. | Prior wave W07 confirmed → M4 evidence | 5 |
| W09 | Two adopter pilots and sign-off — Use eprocesses first, then ExactCIs, with proof of unchanged scientific behavior. | Prior wave W08 confirmed → M4 evidence | 5 |
| W10 | Self-host, harden and release decision — Qualify PkgFlight itself and freeze external product claims after security review. | Prior wave W09 confirmed → M5 evidence | 3 |

## Hard checkpoints

- **W00:** actual source and registry status recovered or explicitly labelled inaccessible; all interface conflicts decided before writing product code.
- **W01–W03:** safe installed CLI, static `doctor` and deterministic source-gate refusal. **No candidate/publish claim.**
- **W04–W05:** one-time build, installed wheel/sdist checks, sealed manifest, independent offline verifier with mutation tests. **Offline qualification only.**
- **W06–W07:** staged registry readback, GitHub permission separation and protected production pathway. Real index uploads require separate authorisation.
- **W08:** safe template/adoption preview and apply with approved diff; no spontaneous user-repository changes.
- **W09:** eprocesses then ExactCIs; separately recorded independent scientific/installed-package controls.
- **W10:** self-hosted qualification, independent security review and explicit GO/HOLD; not automatic publication.

## Allowed concurrency

- W02-T01 / W02-T02 / W02-T03 may develop independently after W01-T02, then integrate at W02-T04.
- W04-T02 and W04-T03 may develop independently after W04-T01, then integrate at W04-T04.
- W07-T01 may proceed after W03-T05 while W04–W06 remain in development, but production workflow depends on all earlier specified tickets.
- W08 can be prototyped after W02-T03, but adoption rollout is held until evidence engine and authority boundary are complete.
- W09 adopter baselines may be read independently, but no applying/migrating/publishing before their named predecessors.

## Scope and commit discipline

Each task is a size **S** PR with one coherent feature or assurance improvement. Do not combine algorithmic product gates with template migration or index publication in one PR. Red negative tests are included in the same PR as their positive path; review receipts are committed or attached with exact SHA and command outputs.

## Handoff

Use [`agents/IMPLEMENTATION_HANDOFF.md`](agents/IMPLEMENTATION_HANDOFF.md) to initiate each ticket. [`task_index.json`](task_index.json) is the single machine-readable task DAG.
