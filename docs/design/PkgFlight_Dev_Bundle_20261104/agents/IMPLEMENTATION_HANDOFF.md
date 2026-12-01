# PkgFlight — in-repository agent handoff and execution protocol

## Governing project contract

Implement PkgFlight as a deterministic, fail-closed Python package qualification and protected distribution workflow. Treat [`../spec/01_PRODUCT_CONTRACT.md`](../spec/01_PRODUCT_CONTRACT.md) through [`../spec/08_ADOPTION_AND_OPERATIONS.md`](../spec/08_ADOPTION_AND_OPERATIONS.md) as the **proposed v1 normative baseline** only after W00 reconciles any existing code or recovered original specification. Do not present design docs as existing functionality. No arbitrary source edits or publishing without source authority.

## Agent startup prompt (paste verbatim, then replace task ID)

> You are implementing **PkgFlight**, a release-assurance system for Python packages. First read `README.md`, `registers/DECISIONS_AND_PROVENANCE.md`, `WAVES.md`, `TASK_INDEX.md`, and the exact task file for `PF-Wxx-Tyy`. Check actual repository remotes, default branch, HEAD SHA, worktree cleanliness, and predecessor task receipts. Do not invent code, tests, PyPI releases or already completed gates. Implement **only** the stated task, its direct positive and adversarial tests, and required contract/docs updates. Keep functional core separate from adapters; never disable minimum gates or grant publishing authority to source/test jobs. No release, merge or adopter modification unless explicitly separately approved. Run focused checks and clean installed-artifact checks when relevant. Finish with exact changed paths, SHA, commands/exit codes, gate evidence, test evidence, independent review outcome and remaining blockers. Do not start the next task automatically.

## Before opening an implementation PR

1. Verify no predecessor is `NOT STARTED`, blocked, or missing acceptance receipts.
2. Read `registers/RECONCILIATION.md` and `registers/CONTRACT_FREEZE.md` created in W00. If absent, stop; the original implementation may exist under a different name/account.
3. Select the **specific task** from `task_index.json`. Record task ID and allowed path set in the PR description.
4. Inspect the current production/source version and tests rather than relying on historical candidate numbers.
5. Create a small working branch with no unrelated refactor.

## Standard PR structure

```markdown
### Task / scope
- Task: PF-Wxx-Tyy
- Predecessors: <IDs + merged SHAs>
- Source branch + starting SHA: <values>
- Included paths: <exact list>
- Explicit exclusions: <what this PR does not change>

### Behaviour and contracts
- Inputs/outputs:
- Deterministic function signatures / schema revisions:
- Failure/refusal modes:
- Compatibility changes:

### Evidence
- Positive tests: <command, exit, evidence>
- Negative/mutation tests: <command, exit, evidence>
- Installed artifact tests: <when applicable>
- Source SHA and dependency lock/toolchain versions:
- Gate IDs and receipts:
- Independent reviewer:

### Decision
- Ready for next task? YES/NO
- Remaining blockers:
- Production publishing authorised? NO (unless explicitly approved separately)
```

## Review priorities

Review functional behaviour, trust boundaries, independent evidence and compatibility **before** style. Check mandatory negative cases; test that a missing command, stale source hash, damaged wheel, absent human approval, changed index bytes, or secret in logs remains detectable. Do not “repair” red goldens by rewriting expected values without an independent reference.

## W00 reconciliation policy

An existing package may already implement compatible names, schemas or commands. Compare carefully before replacing; preserve backwards compatibility and record an ADR for any intentional breaking change. If no source can be recovered, W01 may initialise a new repository **only after** the maintainer authorises its location and clean history. The repository name in this bundle is historical intent, not evidence of a live remote.

## Forbidden shortcuts

- Skipping W00 and generating a fresh unrelated project as though it were existing PkgFlight.
- Using mutable Git tags, floating CI actions or mutable artifact stores as proof of release identity.
- Treating approval JSON in the repository as a human GitHub environment approval.
- Rebuilding a sealed candidate in a publish job.
- Using `pip --extra-index-url` to select unpinned dependencies from multiple registries in release qualification.
- Claiming reproducibility, formal verification, published status or safety without the corresponding independent evidence.
- Publishing package versions for either adopter merely to complete W09.

## Compact wave-completion receipt

```yaml
wave: Wxx
accepted_task_ids: []
merged_shas: []
source_sha: UNRESOLVED
schemas_reviewed: []
required_gate_coverage: []
positive_test_evidence: []
negative_test_evidence: []
installed_artifact_verification: NOT_APPLICABLE
independent_reviewers: []
blockers: []
publication_action_taken: false
next_wave_authorised_for_development: false
```
