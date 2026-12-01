# 02 — Architecture, state machine and package layout

## Functional core, imperative shell

```text
                  pkgflight CLI (argparse; thin)
                           |
          project loader / policy validator / path guard
                           |
     +---------------------+-----------------------+
     |                     |                       |
  READ-ONLY              GATE CORE            CANDIDATE CORE
  inventory          evaluate(config, facts)  seal(checked facts,
  config parse       -> immutable results     artifact metadata)
  metadata parse     aggregate results        verify() offline
     |                     |                       |
     +-------------- ADAPTER BOUNDARY ---------------+
                            |
             Git / subprocess / build / filesystem
             Copier / GitHub Actions / index readback
                            |
               protected publishing workflow
               (never inside PR-check core)
```

Core functions accept plain, typed values; produce new values. No global mutable state, shell interpolation, implicit network calls, untrusted code imports or hidden clock reads in the core. Clock and environment observation enter as explicit adapter inputs.

## Target `src/` tree (proposed, not current repository inventory)

```text
src/pkgflight/
  __init__.py              # version exposed from package metadata or single source
  __main__.py              # python -m pkgflight
  cli.py                   # argparse routing, no business rules
  types.py                 # immutable enums, dataclasses, typed errors
  config.py                # tomllib parse -> validated PolicyV1
  paths.py                 # safe root-anchored relative path handling
  inventory.py             # pyproject, package layout, Git facts
  gates/
    registry.py            # G00..G15 metadata and evaluator registry
    evaluate.py            # pure decision/aggregation
    source.py              # source-side gate facts
    artifacts.py           # built artifact fact checks
  adapters/
    git.py                 # subprocess git with argv and bounds
    runner.py              # subprocess tests, approved only
    builder.py             # Python build frontend
    archives.py            # zip/tar metadata reading with limits
    installer.py           # disposable environments and smoke checks
    indexes.py             # TestPyPI/PyPI readback; no credentials in core
    copier.py              # optional extra, dry-run first
  evidence/
    canonical.py           # strict JSON canonical encoding
    schema.py              # schema/version validation
    manifest.py            # candidate construction and hashing
    verifier.py            # offline verifier
    receipts.py            # event/decision recorder
  lifecycle.py             # legal transitions and refusal
  reports.py               # deterministic human/JSON rendering
```

Top-level package must not import `copier`, `build`, `twine`, network libraries or adopter modules. `packaging` is the expected minimal runtime dependency for PEP 440 and normalisation; `tomllib`, `argparse`, JSON, hashing and archive readers are stdlib on Python >=3.11. Keep optional extras explicit. Implementers may justify a different dependency only with an ADR and clean-install test.

## Ports and pure interfaces

- `load_policy(raw_toml: bytes) -> PolicyV1 | ConfigError`
- `inspect_project(root: Path, policy: PolicyV1) -> InventoryV1 | InventoryError`
- `evaluate_gates(policy: PolicyV1, facts: Mapping[GateId, GateFacts]) -> tuple[GateResultV1, ...]`
- `summarise(results, policy) -> QualificationDecisionV1`
- `canonical_bytes(payload: Mapping) -> bytes` (closed JSON subset only)
- `candidate_manifest(inventory, results, artifacts, environment) -> CandidateV1`
- `verify_candidate(manifest_bytes, artifact_root, policy_bytes=None) -> VerifyReportV1`
- `advance_state(state, event) -> State | TransitionError`

External adapters return explicit observations and stderr/exit status. Never let stdout text alone override a failing exit code. Names and function signatures are the normative starting points; changes require synchronising schema, CLI, tests and task index.

## Candidate state machine

```text
DISCOVERED
  -> INSPECTED
  -> SOURCE_QUALIFIED
  -> BUILT
  -> ARTIFACTS_QUALIFIED
  -> CANDIDATE_SEALED
  -> STAGED_UPLOAD_OBSERVED
  -> STAGED_DIGEST_VERIFIED
  -> AWAITING_HUMAN_APPROVAL
  -> PRODUCTION_UPLOAD_OBSERVED
  -> PRODUCTION_DIGEST_VERIFIED
  -> RECONCILED

Any state --required gate fails--> BLOCKED (new candidate required after source fix)
Any external action --transient error--> INCOMPLETE (reconcile/retry, no false success)
```

Transitions are monotone for a **specific candidate digest**, not mutable markers stored only in a local JSON file. A fresh build, changed policy, new commit or changed test environment can create a new candidate identity rather than rewinding a prior release record. Maintain a separate event stream keyed by `candidate_id` and `event_id`. A state may advance only if the immediately required evidence has been validated. `INCOMPLETE` is not a shortcut to `QUALIFIED`.

## Trust boundaries

- **T0:** local static parser: treats repository contents as untrusted data.
- **T1:** test/build executor: runs repository code only on a trusted checkout in sandboxed runner; no publish secrets or OIDC authority.
- **T2:** offline validator: reads bytes only; hash+schema verification; no code execution.
- **T3:** staging publisher: uses isolated TestPyPI OIDC identity with minimal permissions.
- **T4:** production publisher: separate protected GitHub environment; human approval and exact digest check.

No promotion from T1 to T3/T4 simply because tests passed; transition requires receipt verification plus workflow permissions. No `pull_request_target` workflow running untrusted branch code with elevated privileges.

## Error taxonomy

- `CONFIG_INVALID`: unsupported schema, conflicting fields, unknown security-sensitive key.
- `SOURCE_UNRESOLVED`: missing Git SHA, dirty worktree, detached ambiguity without explicit commit, tag mismatch.
- `POLICY_BLOCKED`: required gate fails/unknown/skipped.
- `EXECUTION_FAILED`: command crash, timeout or output cap reached.
- `BUILD_FAILED`: build frontend error or inconsistent artifact set.
- `ARTIFACT_INVALID`: unsafe archive, mismatched wheel/sdist content or metadata.
- `EVIDENCE_INVALID`: malformed schema/hash chain, swapped files or tampered receipts.
- `STAGING_INCOMPLETE`: network/index not observed or remote hash mismatch.
- `AUTHORITY_MISSING`: production action without protected approval.
- `PUBLICATION_INCOMPLETE`: remote partial upload, nonmatching exact bytes, delayed readback.

Failures include machine code, human explanation, gate ID (if any), candidate digest (if available) and recovery hint. No stack trace or secret in default user output.

## Source-of-truth rule

Git revision + reviewed `pkgflight.toml` + a chosen version source + built bytes + observation receipts are separate facts. They become one candidate only through explicit hash binding. Do not infer verified source provenance from a tag name alone, or exact package identity from a wheel filename alone.
