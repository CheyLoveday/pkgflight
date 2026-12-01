# PkgFlight — canonical development bundle

**Design baseline:** `2026-11-04 / v1.0-design`  
**Scope:** Python source-to-release qualification, evidence, governed publication, templates and adoption  
**Execution state:** **DESIGN ONLY**. This bundle contains requirements and task tickets; it is not a claim that PkgFlight functionality exists or that a live release has been verified.  
**Primary identity:** `pkgflight` distribution, `pkgflight` import and CLI; `pkgflight.toml` configuration. Intended repository: `CheyLoveday/pkgflight` (historically proposed; present location not verified).

## Read and execute in this order

1. [`spec/01_PRODUCT_CONTRACT.md`](spec/01_PRODUCT_CONTRACT.md): what PkgFlight guarantees and excludes.
2. [`spec/02_ARCHITECTURE.md`](spec/02_ARCHITECTURE.md): core, adapters, interfaces, state machine and layout.
3. [`spec/03_CLI_AND_CONFIG.md`](spec/03_CLI_AND_CONFIG.md): stable v1 commands, configuration defaults and failure exits.
4. [`spec/04_EVIDENCE_AND_SCHEMAS.md`](spec/04_EVIDENCE_AND_SCHEMAS.md): deterministic binding, manifest schemas and receipt semantics.
5. [`spec/05_GATES_AND_POLICY.md`](spec/05_GATES_AND_POLICY.md): G00–G15 gates, refusal semantics and policy profiles.
6. [`spec/06_SECURITY_AND_RELEASE.md`](spec/06_SECURITY_AND_RELEASE.md): isolation, credentials, Trusted Publishing and promotion.
7. [`spec/07_TEST_AND_ASSURANCE.md`](spec/07_TEST_AND_ASSURANCE.md): independent and adversarial tests.
8. [`spec/08_ADOPTION_AND_OPERATIONS.md`](spec/08_ADOPTION_AND_OPERATIONS.md): pilot migration and recovery procedures.
9. [`registers/DECISIONS_AND_PROVENANCE.md`](registers/DECISIONS_AND_PROVENANCE.md): historical facts, new choices, sources and uncertainties.
10. [`WAVES.md`](WAVES.md) → [`TASK_INDEX.md`](TASK_INDEX.md) → one `tasks/Wxx/TF-xxxx.md` at a time.

## Rules for every implementing agent

- **Do not edit an existing repo** until W00 inventories the source and an explicit path/branch is chosen.
- **Do not publish** to TestPyPI or PyPI merely because the task says to implement the release workflow. External release actions require explicit authorisation and configured protected environments.
- **Do not equate** a successful CLI run, valid JSON, hashes or an LLM assessment with independent verification or cryptographic attestation.
- **Do not rebuild** the release after TestPyPI qualification. Verify and promote the **identical distribution bytes**.
- **Do not make an untrusted PR job eligible for publishing credentials or OIDC write tokens.**
- **Do not claim a tool, schema, CI workflow or package migration is working** until its prescribed executable tests and read-back receipts exist.
- **Do not update golden results to satisfy a failing test** without an independent oracle and review.
- **Do not merge combined waves.** One ticket = one bounded PR with a checkpoint and evidence record.

## Target v1 completion definition

One pure-Python repository can be inventoried without executing its code; assessed against declared local policy; built once into sdist + compatible wheel in isolated CI; inspected, installed and tested in clean environments; bound to a versioned, SHA-256 verified release-candidate manifest; optionally uploaded to TestPyPI with observed digest reconciliation; and, after a human-protected approval, published to PyPI with the same bytes. The final result is an auditable, fail-closed release record. The initial external pilot is `eprocesses`; ExactCIs follows only after the first pilot is qualified.

## Files and responsibilities

| Path | Content |
|---|---|
| `spec/` | Normative requirements and invariants |
| `contracts/` | Proposed v1 JSON Schemas; freeze before implementing evidence writers |
| `examples/` | Illustrative config/receipts/workflow contract; not production secrets or live provenance |
| `tasks/W00` … `tasks/W10` | Review-sized implementation tickets, strictly dependency ordered |
| `TASK_INDEX.md` + `task_index.json` | Human/machine-readable task registry |
| `gates.csv` | Machine-readable gate ownership and required evidence |
| `agents/IMPLEMENTATION_HANDOFF.md` | Pasteable in-repository execution instructions |
| `registers/` | History, decisions, exclusions, publication checklist |
| `tools/validate_bundle.py` | Offline internal-consistency checker for this **design** bundle |

## Safe validation of the design bundle

```bash
python tools/validate_bundle.py
```

This checks task references, dependency ordering, duplicate IDs, contract JSON, and required file sections. It **does not** test PkgFlight implementation.

## Milestone controls

- **M0 / source freeze:** W00 accepted; actual repository/source state recorded.
- **M1 / read-only product:** W01–W03 accepted; inspection + doctor + gate execution reproducible.
- **M2 / offline candidate:** W04–W05 accepted; build/install/hash-bound verify works without a publishing token.
- **M3 / controlled distribution:** W06–W07 accepted; protected TestPyPI/production infrastructure demonstrated on a disposable test package; production publishing still requires approval.
- **M4 / migration:** W08–W09 accepted; `eprocesses` then ExactCIs pilot receipts, not just green source tests.
- **M5 / productisation:** W10 accepted; self-hosting, support matrix, security review and release decision.

**Authority:** A completed task or wave authorises review of the next scope. It never implicitly authorises a public package release, irreversible repository rewrite, migration merge or production credentials.
