# PkgFlight — consolidated v1 design snapshot

**2026-11-04**. Generated concatenation of `spec/01`–`spec/08` for portable single-file review. In case of inconsistency, the individually maintained files under `spec/` and W00 reconciliation record govern. This snapshot does not contain all per-task checklists; consult `TASK_INDEX.md`. **No feature implementation or publication status is asserted.**

---

<!-- BEGIN SOURCE: spec/01_PRODUCT_CONTRACT.md -->

# 01 — Product contract and scope

## Objective

PkgFlight qualifies the **actual bytes** intended for release from a specified, immutable Python project source revision. It provides deterministic gates, policy-driven refusal, machine-verifiable manifests, audit receipts and protected publication orchestration. It is not a package build backend, interpreter, CI provider, full supply-chain trust proof or replacement for statistical/scientific validation of the package itself.

## Actors and authority

- **Developer:** inspects and fixes a repository; can produce local dry-run and candidate reports without credentials.
- **Maintainer:** reviews approved project policy, candidates, failures and exceptions.
- **CI runner:** runs specified tests and builds in a bounded ephemeral environment; holds no release authority by default.
- **Publishing workflow:** separate protected GitHub Actions jobs; receives OIDC only in the specific publish job.
- **Human approver:** makes an explicit external decision to enter the production-publishing environment.
- **Verifier:** independently checks local candidate files against manifest and evidence without downloading or running code.

## v1 in scope

1. Modern pure-Python, PEP 517/518/621-compatible source trees with one distribution and one normal `pyproject.toml`.
2. Normalised package identity using PyPA `packaging`; strict declared version and supported-interpreter consistency.
3. Safe metadata/static source inventory without importing or executing the project.
4. Declarative gate profiles with typed, deterministic outcomes and immutable policy digests.
5. Process-isolated command runners **only after local trust and explicit configuration**, with safe argv arrays, bounded timeouts and output limits.
6. Fresh sdist + wheel built with `python -m build` default behaviour (wheel derived from sdist) in a clean source checkout; one immutable candidate artefact set.
7. Archive inspection; metadata/record checks; clean-environment wheel and sdist install/smoke checks; declaration of exactly which Python environments were actually tested.
8. Canonical candidate manifests and SHA-256 artifact hashes; offline schema, filename, source and receipt verification.
9. Staging index publication with bounded retry and exact digest comparison; protected production publication of **identical files**; no rebuild.
10. Project generation and carefully reviewed updating through a version-pinned Copier template.
11. First adopter `eprocesses`, then ExactCIs; separate pilot qualification from actual PyPI publication decisions.

## v1 out of scope

- Binary wheels, cibuildwheel, cross-platform native builds, Rust/C/CUDA extension packaging.
- A generic orchestration engine, task queue, UI dashboard, package registry, signing CA or package proxy.
- Automatic semantic-release version inference, auto-incrementing versions, hands-free production publishing.
- Formal proof of package behaviour; proof that CI or a compromised runner is intrinsically trustworthy.
- Network/dependency vulnerability scans that pretend full dependency provenance; such scans may be separately integrated later.
- Automatic modifications to adopter code/test outcomes, dependency resolution or historical Git branches.
- Mandating that `eprocesses`, ExactCIs or PkgFlight have a particular latest version before their real repository histories are inspected.

## Normative invariants

| ID | Invariant and observable violation |
|---|---|
| PF-I01 | Every gate outcome has a stable gate ID, rule version, subject, status and evidence; missing required evidence is not `pass`. |
| PF-I02 | `doctor` and `inspect` do not import, run or write into the target project; report writes require explicit `--output`. |
| PF-I03 | A dirty/unresolved Git source cannot become a publishable qualified candidate. |
| PF-I04 | Candidate subject binds source commit SHA, policy digest, build environment identity, distribution metadata and artifact SHA-256. |
| PF-I05 | Package name/version are checked against built wheel and sdist metadata, policy and requested tag; no silent normalization mismatch. |
| PF-I06 | A candidate never changes artifact bytes after its manifest is sealed; changing bytes creates a new candidate ID. |
| PF-I07 | Missing, skipped, timed-out or failed required gates block qualification; warnings cannot override block status. |
| PF-I08 | The verifier is deterministic, offline, non-executing and does not trust filenames, JSON metadata or logs without digest validation. |
| PF-I09 | CI PR and fork jobs never receive publishing credentials or `id-token: write`. |
| PF-I10 | TestPyPI and PyPI are configured as separate trusted publisher targets with distinct approval boundaries. |
| PF-I11 | Production publication requires an explicitly approved, protected GitHub environment and checks exact staged bytes. |
| PF-I12 | Upload retries are idempotent-by-observed-file-hash; partial publication is not treated as success. |
| PF-I13 | No mutable `latest`/unreviewed template ref can silently change a reviewed adopter plan. |
| PF-I14 | Every adoption write is preceded by a reviewed diff; generated files cannot overwrite untracked or symlinked paths. |
| PF-I15 | Exact scopes/versions/claims are recorded; untested Python versions and absent artifacts cannot appear as covered. |
| PF-I16 | Historical claims about publication and repository state are never substituted for fresh source/index readback. |

## Expected deliverables and metrics

- CLI passes installation from its own sdist/wheel in a clean environment.
- `pkgflight doctor` yields stable JSON and text for the same repository/policy inputs.
- Required gates refuse 100% of targeted mutation fixtures in `spec/07_TEST_AND_ASSURANCE.md` (a test target, not a claim of achieved coverage).
- Offline verifier detects one-bit corruption, swapped artifacts, changed policy and absent gate receipts in fixture tests.
- A CI test package demonstrates exact sha256 equality between candidate, staging download and production download, subject to human release authorisation.
- Two adopter reports compare before/after behaviour, public API, source tests and built distribution installs, without changing the scientific behaviour of either package.

## Release-facing claim hierarchy

`designed` ≠ `implemented` ≠ `tested` ≠ `qualified` ≠ `staged` ≠ `published` ≠ `reconciled`. Documentation, dashboards and user-facing reports must label one explicit achieved state with linked evidence; never collapse all states into “ready”.

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/02_ARCHITECTURE.md -->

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

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/03_CLI_AND_CONFIG.md -->

# 03 — Stable v1 CLI and `pkgflight.toml`

The names below are the **consolidated implementation baseline**. Earlier discussions established the `pkgflight` CLI and `pkgflight.toml`, but the original full CLI file was not recoverable; these exact subcommands must be treated as a design decision, not a claim about an already shipped interface.

## Command contract

| Command | Side effects | Purpose and contractual output |
|---|---|---|
| `pkgflight --version` | none | installed product version; no project code import |
| `pkgflight inspect --repo PATH [--format text\|json] [--output FILE]` | read only; optional explicit report file | Git/project/pyproject inventory, blockers; no project code executed |
| `pkgflight doctor --repo PATH [--config pkgflight.toml] [--format text\|json]` | read only | local configuration and structural readiness; report what cannot be checked without execution |
| `pkgflight plan --repo PATH [--profile pure-python] --output PLAN` | creates named plan file only | planned gates, inputs, risks and proposed commands; safe to review offline |
| `pkgflight check --repo PATH --plan PLAN --output DIR` | runs explicitly configured local commands in isolated work area | source checks, unit checks, evidence and structured outcomes; no publish |
| `pkgflight candidate --repo PATH --plan PLAN --output DIR` | creates immutable dist and report files in explicit output directory | source gate, build, archive scan, installs, seal manifest; no network publish |
| `pkgflight verify --candidate DIR [--format text\|json]` | read only | offline schema/digest/gate/transition verification, non-executing |
| `pkgflight report --candidate DIR [--format text\|json]` | read only | render verified status and missing evidence; report must first invoke verifier |
| `pkgflight init --template REF --destination PATH [--dry-run]` | dry-run by default; writes only after `--apply` | generate reviewed new project via Copier, no merge/publish |
| `pkgflight adopt --repo PATH --output PLAN [--apply]` | default writes plan only; `--apply` gated by reviewed diff | propose minimal changes to existing repo, never rewrite project history |
| `pkgflight sync --repo PATH --output PLAN [--apply]` | default preview only; `--apply` gated by clean worktree | deterministic template version-drift plan and optional Copier update |

**Non-command:** a local `pkgflight publish` is *not* in v1. Publishing is an isolated GitHub Actions workflow consuming a sealed candidate and an approval. This removes a high-risk credential path from the general CLI.

## CLI operational requirements

- Every command supports `--help`, `--format json` (where documented), `--repo` path resolution relative to the invocation directory, and `--no-color` where text UI is coloured in later releases.
- All default standard output is human-readable. JSON output is one complete JSON object and has a declared `schema_version`. Diagnostics go to stderr; no interleaved progress lines in JSON stdout.
- `--output` paths must be explicit for writes. Existing output files/directories cannot be silently overwritten; require intentional `--replace-output`, with root/boundary checks, and never replace a project source file by default.
- Executing tests/build is a distinct trust step from static inspection. `check` and `candidate` must refuse unapproved commands and dirty source for release qualification.
- `--dry-run` is the default for template operations; `--apply` requires reviewed plan digest, clean worktree, safe path set and explicit operator invocation. Never silently fall back to an unsafe action.
- CLI never interpolates shell strings. Commands are `argv` arrays passed with `shell=False`; no reliance on `bash -c` for user-configured gates.
- Timeouts, retries, maximum stderr/stdout and archive limits are explicit bounded defaults recorded in the resulting evidence.

## Exit codes

| Exit | Meaning |
|---|---|
| `0` | requested read-only operation passed, or all relevant required gates qualified |
| `2` | ordinary policy refusal (`BLOCKED`), including skipped required gates |
| `3` | malformed arguments, config or unsupported schema/version |
| `4` | external execution, environment, network or build failure (`INCOMPLETE`) |
| `5` | evidence integrity violation (tamper, hash or schema inconsistency) |
| `6` | forbidden operation or missing authorisation boundary |

No tool returns `0` for a partially performed command; rendering a report about a blocked candidate must signal the blocked state in machine output even when file rendering itself succeeds. `verify` exits nonzero for missing required evidence. A user-invoked `report` can exit `0` on a valid *report rendering* while still reporting an explicit candidate decision of `BLOCKED`; never present its exit code as release qualification.

## Configuration source and precedence

1. Explicit `--config` path inside approved project root.
2. `<repo>/pkgflight.toml`.
3. No implicit user-global or remote policy file. Absence of config is a `doctor` finding and blocks `candidate`, unless a reviewed built-in policy file has been explicitly selected.

Security-sensitive settings (`allow_publish`, credential paths, arbitrary shell execution, unchecked filesystem exclusions) are **not valid keys** in v1 configuration. CI publish authority is external. Unknown keys fail closed. TOML is parsed by `tomllib` with `contracts/pkgflight-config-v1.schema.json` validation after TOML-to-JSON conversion; no dynamic evaluation.

## Example config

See [`../examples/pkgflight.toml`](examples/pkgflight.toml). Fields:

- `[project]`: exact distribution name; import-smoke paths; approved `requires_python` target list (separately checked against wheel metadata).
- `[policy]`: `profile`, gate IDs that are required, warnings-as-errors flag.
- `[[checks.commands]]`: stable unique ID, argv array, timeout, required flag. Repository-authored commands execute only after the trust boundary is confirmed.
- `[artifacts]`: allowlisted include paths, forbidden patterns, expected wheel root package content, size limits; no `**`-style exclusion that suppresses uninspected secrets silently.
- `[release]`: immutable intended tag, public project name, explicit environments, `require_human_approval=true`.

## Planned dependency strategy

Base runtime: Python `>=3.11` and `packaging`; command parsing and TOML use stdlib. Optional template extra installs Copier. Build runner dependencies are explicit developer/CI tooling, not mandatory for `import pkgflight`. Test `pip install --no-deps` only when testing intentional no-dependency functions, and separately verify a normal minimal install and extras. Advertised Python versions must correspond to actual CI results; initial qualification matrix is 3.11–3.13, with additional interpreters enabled only on passing evidence.

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/04_EVIDENCE_AND_SCHEMAS.md -->

# 04 — Evidence identity, canonical JSON and schema contracts

## Terms

- **Source subject:** full Git commit SHA, trusted repository locator, clean worktree observation, requested tag/version metadata.
- **Policy subject:** exact bytes of `pkgflight.toml` and resolved gate-policy JSON; record two SHA-256 digests.
- **Build subject:** source commit, build backend and pinned toolchain versions, interpreter/platform, invocation args and environment allowlist.
- **Artifact subject:** wheel and sdist bytes, normalized distribution name/version, role and verified SHA-256.
- **Check evidence:** gate ID, rule revision, status, subject digest and optional log/fixture digests; untrusted raw logs do not become truth by being hashed.
- **Candidate:** immutable set of source/policy/build/artifact/check claims with a stable canonical candidate ID.
- **Verification receipt:** evidence that an independent verifier actually recomputed hashes and checked policies at a specific run, not a signature and not a proof of correctness.
- **Publication record:** witnessed index state (filename/version/hash/url/index and observation timestamp) for one immutable candidate.

## Canonicalisation profile (`pkgflight-json-v1`)

1. UTF-8 JSON object; no Byte Order Mark. JSON keys must be unique; duplicate keys hard-fail on parsing.
2. Permitted: JSON object, array, string, integer, Boolean and null. **Floats/NaN/Infinity are forbidden**; numeric durations use integer milliseconds or decimal strings only.
3. Objects sorted by Unicode scalar ordering of keys; arrays retain specified order (gate results are pre-sorted by gate ID; artifacts by role + filename); no arbitrary sorting during general canonicalization.
4. Serializer: UTF-8, `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`, `allow_nan=False`, trailing newline **absent**. Reject non-NFC strings before encoding rather than silently normalizing.
5. Path strings must be repository/output-root-relative POSIX paths; reject `..`, absolute paths, backslashes, drive prefixes, NUL, duplicate canonical path and symlink traversal.
6. Candidate subject ID: `sha256` of `b'pkgflight:candidate:v1\n' + canonical_bytes(candidate_subject_without_candidate_id)`. Represent as lowercase hexadecimal with `sha256:` prefix.
7. Every artifact checksum is SHA-256 of the **raw bytes**, not of a JSON projection, decompressed member, filename or temporary-path representation.
8. The `candidate_id` is stable only for identical subject JSON. Build outputs that differ (including timestamps) correctly yield different candidate identities. Reproducibility is tested separately; never asserted by the ID algorithm.

The reference implementation must use shared `canonical_bytes` and `candidate_id` functions and a golden byte-for-byte JSON test. The verifier must reject alternate canonical encodings that change the declared candidate ID, while safely accepting whitespace-reformatted input only if it canonicalizes to the same validated subject and the manifest transport format explicitly permits it.

## Schema source of truth

| Schema | File | Required fields/role |
|---|---|---|
| `pkgflight-config/v1` | `contracts/pkgflight-config-v1.schema.json` | project/policy/commands/artifacts/release config |
| `pkgflight-gate/v1` | `contracts/gate-result-v1.schema.json` | source digest, gate ID, revision, status, evidence digests |
| `pkgflight-candidate/v1` | `contracts/candidate-v1.schema.json` | source, policy, build, sorted gate results and artifact descriptors |
| `pkgflight-publication/v1` | `contracts/publication-v1.schema.json` | observed exact registry files, index, candidate ID, event ID |

Each schema must use `additionalProperties:false` for security-bearing objects; optional extensions require a version bump or an explicitly reserved `extensions` namespace. `schema_version` is mandatory and unknown versions fail closed. V1 readers do not silently upgrade future versions.

## Candidate manifest bundle

```text
candidate/<candidate-id>/
  candidate.json                 # manifest, immutable once sealed
  receipts/
    source.json                  # source checks (hash-bound)
    checks.json                  # aggregate gate result record
    installs.json                # clean venv installed-artifact observations
    verifier.json                # non-executing offline verification witness
    stage.json                   # optional, recorded after staging
    production.json              # optional, recorded after approval/upload
  artifacts/
    <distribution>-<version>.tar.gz
    <distribution>-<version>-py3-none-any.whl
  logs/                          # redacted, bounded, hash-listed, optional
```

Manifest describes exact files, and each receipt refers back to its candidate. Stage/production observations are **append-only** and do not change candidate.json or artifact content; they do not enter the original candidate ID. A partial staging upload can be retried only after remote inspection confirms the exact uploaded bytes or confirms no conflicting files exist.

## Integrity verification order (offline, no dynamic imports)

1. Locate candidate root and enforce path/symlink/archive protections.
2. Parse strict schema version and duplicate-key-safe JSON.
3. Recompute canonical candidate subject digest and candidate ID.
4. Recompute each artifact SHA-256 and size; verify unique role/name/path.
5. Validate independent gate receipt digests, gate IDs, rule revisions, subject binding and policy digest.
6. Confirm all required gates exist and have `pass` status; required `warn`, `skip`, `error` or missing receipts block.
7. Verify state transitions in order; lack of stage/production evidence means no stage/production claim.
8. Emit machine-readable verification result with exact failures. The verifier must not invoke `pip`, shell, Git, Python imports from the project, index calls or HTTP.

## Provenance and authority limits

A SHA-256 digest detects changes relative to an independently trusted expected value; it does not prove who created bytes, that the build runner was uncompromised or that the code is correct. Signed Git tags and PyPI Trusted Publisher attestations add different provenance claims, which must be verified under their own policy. Treat CI logs as observations only. A valid cryptographic attestation cannot override a failed required content or scientific test.

## Receipt retention and privacy

Receipts contain source SHA, tool versions, gate IDs, relative paths, hashes, result statuses and security-relevant observations. Keep credentials, tokens, PII, absolute home directories and private file contents out of stored evidence. Test redaction by injecting known canary secrets into stdout/stderr; the canary must not appear in reports or archival logs. Redaction alone is not a guarantee—release jobs should not expose secrets to untrusted tests at all.

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/05_GATES_AND_POLICY.md -->

# 05 — Gate registry, policy and refusal semantics

## Deterministic gate contract

`GateResultV1 = (gate_id, rule_revision, subject_sha256, status, required, evidence_sha256[], reason_code, summary)`.
Statuses: `pass`, `fail`, `warn`, `skip`, `error`. Missing or unknown outcomes are never implicitly `pass`.

`QualificationDecisionV1`: `QUALIFIED` iff every required gate is present and `pass`, all dependent evidence and source/policy bindings verify, and no blocking artifact/integrity error exists. Else `BLOCKED` for actual negative evidence, `INCOMPLETE` for missing observations/execution uncertainty, or `INVALID` for corrupted evidence/policy. Warnings may be tolerated only for optional advisory gates with a declared policy reason; configuration cannot convert mandatory security gates into optional.

## Gate registry

| ID | Condition and expected evidence | Mandatory by milestone |
|---|---|---|
| G00 | config/schema valid; known profile; no unknown security keys | all |
| G01 | Git SHA resolved, clean checkout, no untracked release inputs | M1+ |
| G02 | distribution identity, tag/version and Python support consistent | M1+ |
| G03 | repository file and symlink inventory, no forbidden source paths | M1+ |
| G04 | approved source checks executed: tests/format/type/docs according to policy; explicit exit codes | M1+ |
| G05 | build toolchain/backend versions and build environment pinned/recorded | M2+ |
| G06 | isolated sdist + wheel completed once from exact source | M2+ |
| G07 | archive and metadata scanned: traversal, symlinks, unsafe paths, secrets/caches, missing runtime files | M2+ |
| G08 | wheel installed in clean env; root import and advertised CLI smoke passed | M2+ |
| G09 | sdist installed/rebuilt in clean env; runtime smoke passed; wheel/sdist identity consistent | M2+ |
| G10 | mandatory environment matrix and dependency extras executed/recorded; unsupported cells not advertised | M2+ |
| G11 | candidate seal: SHA-256, schema, policy, source and receipt binding valid | M2+ |
| G12 | independently executed offline verification accepted | M2+ |
| G13 | TestPyPI exact files observed at index and SHA-256 match candidate | M3+ if staging used |
| G14 | protected production authorisation + exact same artifact set attested in handoff | M3+ for production |
| G15 | PyPI exact files observed, SHA-256 match candidate, partial cases reconciled | M3+ for production |

See [`../gates.csv`](gates.csv) for the machine-readable registry. Gate `G14` cannot be fulfilled solely by an untrusted local JSON file saying `approved:true`; approval is witnessed by the protected GitHub environment or equivalent independently controlled authority.

## Profiles

- **`pure-python` (v1 required):** G00–G12 for offline candidate, G13 for staging, G14–G15 for production. Source checks G04 are explicit `argv` commands reviewed in the repository. Extra tests follow declared metadata and supported Python versions.
- **`inspection-only` (v1 required):** G00–G03; cannot produce a publishable candidate even if all pass.
- **`binary-extension` (unsupported until future ADR):** `candidate` fails `CONFIG_INVALID` rather than silently executing a weak profile.

Gates cannot all be disabled via `pkgflight.toml`. Keep a hard-coded minimum release policy for immutable source, metadata, secure archive, installs, digest verification and human release authority. Optional projects may add extra checks but cannot remove these without a future signed policy migration and explicit version bump.

## Dependency order

```text
G00 -> G01/G02/G03 -> G04 -> G05 -> G06 -> G07 -> G08/G09/G10 -> G11 -> G12
G12 -> G13 -> G14 -> G15
```

Even if a failed gate makes subsequent actions unsafe, record downstream gates as `skip` with `reason_code=BLOCKED_BY_DEPENDENCY` and explicit dependencies; never omit them and then assert that they passed. `check` may stop early but the final report must enumerate all expected gates and their status.

## Required rejection matrix

- Dirty Git, untracked runtime input or moved tag → `G01 fail`.
- Package version differs between tag and wheel/sdist metadata → `G02 fail`.
- A symlink exits the source root, wheel includes `../`, archive size/decompression exceeds limits or two entries normalize to same path → `G07 fail`.
- Test command timed out / crashed / no approved runner → `G04 error` or `skip`, final `INCOMPLETE`, not qualified.
- Wheel import passes but sdist installation fails → `G09 fail`.
- Test matrix claims Python 3.14 but no 3.14 runner evidence → `G10 fail`.
- One artifact's hash changes after sealing → `G11` or `G12 fail` with integrity exit code.
- Staging has only wheel but candidate expects both wheel and sdist → `G13 fail/incomplete`, no production promotion.
- Protected approval absent or wrong candidate → `G14 fail`; no OIDC publish.
- Production registry serves unexpected hash → `G15 fail/incomplete`, report incident and withhold success.

## Reproducibility semantics

A single isolated build proves a recorded build passed under that runner, **not** that the artifacts are universally bit-reproducible. A second clean-run comparison is a separate test with exact toolchain/source equality; matching hashes strengthen evidence, mismatches block any claim of bit reproducibility and require investigation. Gate policy records tested reproducibility scope only.

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/06_SECURITY_AND_RELEASE.md -->

# 06 — Threat model, protected CI and release authority

## Security objectives

Prevent unreviewed repository code, generated templates, compromised reports or changed artifact bytes from gaining production publication authority. A green CI status is necessary but not sufficient: source identity, candidate identity, stage index readback and protected approval must be bound to the same candidate. Design assumes the GitHub runner and PyPI identities are trusted only within documented, narrow boundaries; cannot prove those third-party systems uncompromised.

## Threats and required mitigations

| Threat | Mitigation | Negative verification |
|---|---|---|
| Malicious PR executes build hooks | PR runner has `contents:read`, **no** OIDC or PyPI secret, no trusted publish workflow; no `pull_request_target` checkout of untrusted branch | Fork simulation asserts empty credentials and `id-token:write` absent |
| Unreviewed policy removes checks | security minima outside user config, reviewed config digest, unknown fields rejected | Policy mutation cannot skip G01/G07/G11/G12/G14 |
| Shell injection via config | argv vector; `shell=False`; explicit executable allowlist and output limits | `;`, `$()`, spaces and Unicode controls remain literal arguments |
| Path traversal or symlink attack | root-anchored paths, lstat/no symlink follow where appropriate, archive traversal guard, cap entry count and expanded bytes | `../../`, absolute member, symlink escapes, nested archives, name collisions fail |
| Repo/test contaminates build environment | clean ephemeral isolated runner/workspace; clean Git SHA, no credentials in runner, toolchain pinned and recorded | Deliberate `PYTHONPATH` injection / missing pinned backend fails |
| Stale artifacts swapped after checks | SHA-256 at seal, before upload and index readback; immutable CI artifact reference | Replace one byte and require failure before publish |
| Partial/ambiguous index upload | remote list/readback before retry; conflict on differing hash; no overwrite | Upload only wheel, retry; detect exact state without false success |
| Malicious Copier template/hooks | allowlisted signed/pinned ref, trust mode, no implicit unsafe tasks, show diff before apply | Unpinned/unsafe template refused; malicious path write stopped |
| Forged approval JSON | approval checked from protected GitHub environment job, not repo text | PR-supplied `approved:true` cannot pass G14 |
| Leaky logs | secret-free build job, redact known patterns, bounded logs, canary scan; default report includes digests not raw logs | Canary token never appears in report/retained logs |
| Changed signed tag | fetch tag object and commit SHA at release, verify expected signed-tag policy if configured | Tag moved after build leads to refused release |

## Workflow separation

```text
PR / main verification (read-only permissions)
      |
      v
Source qualification + isolated one-time build
      |
      v
Artifact smoke + candidate seal + offline verifier
      |
      v
Immutable CI artifact upload (archive digests captured)
      |
      v
TestPyPI protected staging job (distinct OIDC trust identity)
      |
      v
Index download of exact wheel + sdist, hash readback
      |
      v
GATE: human-protected `pypi` GitHub environment
      |
      v
Download identical candidate CI artifact -> verify SHA again
      |
      v
PyPI OIDC publish -> public index readback -> reconciliation receipt
```

No build or source/test execution in production publish job. Separate test and production trusted publisher registrations; pin action versions to reviewed full commit SHAs, update through dedicated controlled maintenance PRs. Minimal explicit `permissions`; only publish jobs get `id-token:write`, and only for their protected environment. Prefer `workflow_dispatch` with exact candidate ID and Git SHA plus immutable artifact locator rather than an unconditional tag-triggered upload. Trigger may be a tag but must still check candidate and approval.

## Index promotion contract

1. TestPyPI upload uses only files whose candidate manifest hash was checked immediately before upload.
2. Index readback downloads exact `name==version` wheel **and** sdist separately, no dependency resolution. Compute sha256 locally; require equality with sealed candidate.
3. For dependency installation: install vetted dependencies from controlled PyPI source separately, then install exact downloaded test artifact locally and run smoke + `pip check`. Do not rely on `--extra-index-url` to mix TestPyPI and PyPI indexes indiscriminately: it creates dependency-confusion potential.
4. Retry only bounded transient 429/5xx/network/index-visibility errors (e.g. ≤3 attempts with exponential backoff and max elapsed window as policy). A 409/conflicting hash, auth failure, missing file after deadline or project-name mismatch is not a success case.
5. Production job re-verifies candidate manifest plus raw artifact hashes before OIDC. It uploads exactly those original bytes, **never a rebuild**.
6. PyPI readback separately checks both file hashes. Archive the production publication record with remote URL, index-reported digests, locally fetched digest, observed time and candidate ID.
7. A partial upload has state `PUBLICATION_INCOMPLETE`; it is never automatically reuploaded blindly. Report and reconcile remote state under maintainer authority.

## PyPI irreversibility

A PyPI filename/version combination is generally not reusable after publication. A damaged release is handled by published correction/new version, with yanking if appropriate; not by replacing the same version or silently altering an archive. Test a disposable project before promoting real packages; publishing to a real project requires explicit user authorisation and independently configured publisher ownership.

## Attestations: distinction from internal receipts

- PkgFlight candidate receipts: local content-digest and gate-evidence binding, **not digital signatures**.
- OIDC Trusted Publishing: CI identity and short-lived scoped publishing credentials.
- PEP 740 attestations: cryptographically bind published files to trusted identity when the publisher provides them; preserve and verify independently if policy requires.
- Optional Git signed tags: source provenance subject to tag-signature trust policy.

Do not say the release was “signed by PkgFlight” unless a separate implemented and verified signing mechanism exists. Current PyPA documentation confirms Trusted Publishing and the official publish action's attestation support; versions and URLs should be resolved and pinned when the workflow is implemented.

## Required infrastructure configuration

- GitHub protected `pypi` environment with required human reviewers, branch/tag restrictions, and no self-approval if available.
- Separate `testpypi` environment (can have different approvals) and distinct Trusted Publisher configuration.
- `contents:read` by default. `id-token:write` in isolated publish jobs only. No long-lived tokens in repository or reusable workflows for PR checks.
- Build artifact retention policy long enough for approval + independent verification, with immutable artifact reference and SHA record. If artifact expired, require **new candidate** with a new approval, not silent rebuild under the old ID.
- No `skip-existing` default. Existence is reconciled by remote filename/digest, not inferred from upload tool exit status.

## Official design references

- PyPA trusted publishing: https://docs.pypi.org/trusted-publishers/
- GitHub Actions package publishing: https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/
- PyPI attestations: https://docs.pypi.org/attestations/
- PyPA build sdist → wheel default: https://build.pypa.io/en/latest/how-to/basic-usage.html

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/07_TEST_AND_ASSURANCE.md -->

# 07 — Testing, mutation coverage and independent sign-off

## Layered test strategy

| Layer | Required control | Scope |
|---|---|---|
| Pure unit | functions have deterministic fixture goldens and no side effects | canonical JSON, config/paths, gate decision, state reducer |
| Property-based | invariants over arbitrary bounded data | paths, hashes, version comparison, sorting, gate completeness |
| Integration | isolated temporary Git fixtures and dummy PEP 517 packages | inspect/doctor/check/build/install/candidate/verify |
| End-to-end offline | candidate -> corrupted bytes -> verifier refusal | no network/credentials/project execution |
| Controlled staging | disposable TestPyPI package with readback | bounded retry, partial upload and exact bytes |
| Controlled production | separate disposable PyPI project after protected approval | no rebuild, exact bytes, publication record |
| Independent assurance | second actor/runner invokes published contract checks | does not trust generator self-reported success |

## Fixture packages (committed, small, synthetic)

- `good-pure`: conventional `src/` layout, static version, `py.typed`, README/licence, basic script entrypoint, valid unit smoke.
- `good-no-pytyped`: valid untyped package; should be accepted when policy doesn't claim typing.
- `broken-metadata`: tag version differs from wheel metadata.
- `broken-sdist`: wheel built successfully from source but sdist omits a runtime file (must fail default build/install).
- `import-side-effect`: import writes marker file; `inspect`/`doctor` must not trigger marker.
- `hidden-dependency`: package works from source but fails minimal clean install.
- `malicious-archive`: zip/tar traversal and symlink escape archive entries.
- `dirty-git`: modified/untracked release inputs and moved tag.
- `conflicting-roles`: duplicate wheel role/name/path and swapped hashes.
- `partial-stage`: mock index returns only one artifact; no success status.
- `fake-approval`: PR-controlled JSON says approved; G14 still refuses.
- `secrets-in-logs`: canary values in stderr/stdout; no leak to persisted report.

## Minimum negative test families

1. **Schema:** missing key, unknown key, wrong type, future schema, duplicate JSON key, floats/NaN, Unicode non-NFC, wrong ordering, malformed SHA, extra unexpected fields.
2. **Paths:** traversal, absolute path, nested `..`, Windows drive, backslash, NUL, symlink chain, casefold collision, Unicode homograph. Document environment-specific case-sensitive behaviour explicitly.
3. **Process:** injected shell tokens remain literal; command nonzero, timeout, kill, huge stdout/stderr, `SIGTERM`, missing executable, unsupported sandbox.
4. **Archive:** overlapping members, declared-size mismatch, decompression over budget, unsafe executable file, wheel `RECORD` mismatch, metadata disagreement, duplicated `dist-info`.
5. **Evidence:** one-byte swap, wheel/sdist swap, copied manifest from different candidate, policy mutation, expired or absent receipt, gate result status flip, wrong source SHA.
6. **Publication:** PyPI identity mismatch, TestPyPI index delay, auth failure, partial upload, 429 retry, repeated upload, conflicting remote hash, no manual approval, digest changed after approval.
7. **Adoption:** dirty worktree, pinned template moved, existing unknown file, conflicting generated changes, no safe rollback, unsupported custom packaging, Copier hooks requesting unsafe permissions.

## Gate-independent verification

- Build candidate with runner A; verify hashes and schema using separate CLI invocation/environment B with no access to source repo or network.
- Golden manifest bytes must be independently generated from a published mini-spec example, not produced by invoking the exact same code under test to generate its expected output.
- Implement at least one independent SHA-256 oracle via `sha256sum`/`shasum`/Python stdlib, one independent PEP 440 normalisation fixture, and a deliberate-manifest mutation suite.
- Do not treat verification of hashes as verification of the scientific algorithms in an adopter. Pilot tests must preserve adopter-specific independent statistical/numerical controls.

## Execution/CI matrix

- Product self-tests: Python 3.11, 3.12, 3.13 on Ubuntu, adding any other interpreter only after it passes. For the pure core, macOS smoke is desirable and should be added when project support is claimed. Windows release support is not v1 certified.
- `doctor`/`inspect` must work from an installed wheel and an installed sdist, not just an editable source environment.
- Every optional `templates` extra must install in a fresh venv and its imports must not be necessary for base CLI startup.
- Staging index runs are not required on every PR; use a mock index for ordinary CI and isolated, authorised disposable live-index tests for release workflow integration.

## Deterministic acceptance commands (target interface)

```bash
python -m pytest -q tests/unit
python -m pytest -q tests/integration
python -m pytest -q tests/mutations
python -m build
python -m twine check dist/*
python -m pkgflight --version
pkgflight doctor --repo tests/fixtures/good-pure --format json
pkgflight candidate --repo tests/fixtures/good-pure --plan tests/fixtures/plan.json --output /tmp/pf-candidate
pkgflight verify --candidate /tmp/pf-candidate --format json
```

The commands are **development targets**, not claims they currently run. Replace fixture paths with actual committed fixture paths and record exact invocations in CI. Failure tests deliberately return nonzero and must assert the expected exit/status.

## Per-ticket Definition of Done

A ticket is done only when: (a) code is committed to the correct repository/branch, (b) target unit and negative tests pass, (c) a fresh clean-install or required integration case passes where applicable, (d) JSON schemas/docs/examples agree with interfaces, (e) no unrelated file changes occur, (f) the PR records command, exit code, interpreter/tool versions, source SHA and evidence locations, and (g) independent review confirms scope and failure handling. A design checkbox alone does not satisfy implementation.

<!-- END SOURCE -->

---

<!-- BEGIN SOURCE: spec/08_ADOPTION_AND_OPERATIONS.md -->

# 08 — Template/adoption boundary, pilots and operational recovery

## Two distinct customer journeys

### New project (`init`)

A pinned Copier template generates a proposed tree including `src/`, tests, `pyproject.toml`, licence, changelog, README, `pkgflight.toml`, CI verification and **disabled** protected release workflow. Defaults are safe, pure Python and minimal. No remote creation, OIDC registration or publishing occurs. Template answers are retained in `.copier-answers.yml` with documented source tag; no custom hooks execute unless user explicitly enables a reviewed, trusted extension.

### Existing project (`adopt` and `sync`)

`inspect` inventories first. `adopt` produces a machine-readable `AdoptionPlanV1` with existing packaging/backend, source API/supported Python, exact file diffs, classification of each proposed change, blocked conflicts and rollback instructions. **Preview is default**. `--apply` requires clean Git, reviewed plan digest and explicit path set; it cannot silently rewrite `pyproject.toml` version/dependencies or remove tests. `sync` compares pinned Copier template version against current version and generates a non-destructive drift report; actual Copier update only with reviewed diff and clean repo, rejecting conflict markers and `.rej` files on completion.

## Pilot 1 — `eprocesses`

Historical design baseline names `eprocesses` as first adopter and notes it was at version `0.1.0` at the time. **Do not assume this is its present version.** Required pilot steps:

1. Locate current canonical source repo and live PyPI identity; record default branch, HEAD SHA, release tags, latest package metadata and open CI/PR work.
2. Freeze source/test baseline and public API. Run current source suite and install from existing package artifacts before making changes.
3. Run static PkgFlight inspection; classify each finding as required release defect, profile mismatch, unsupported feature, optional improvement or uncertain.
4. Create adoption plan and diff; reconcile backend/version/CI interactions without altering algorithmic behaviour or numerical fixtures.
5. Demonstrate a sealed offline candidate and independent verification; stage using disposable or authorised TestPyPI package and reconcile exact wheel/sdist digests.
6. The next actual `eprocesses` publication is **separately authorised**; do not publish version `0.1.0` again or infer version advancement from this bundle.
7. Store before/after runtime/API/testing/release-evidence comparison as reusable pilot acceptance receipt.

## Pilot 2 — ExactCIs

ExactCIs contains substantial statistical correctness and release security requirements. Its earlier public-export task explicitly required a clean public history, stable design-aware API, independent numerical checks, clean wheel/sdist, metadata/citation/CI consistency, and human-controlled TestPyPI→PyPI flow. PkgFlight must **consume those package-specific checks** rather than replace them with generic release-check success. Inspect current `ExactCIs` and `ExactCIs-public` and their release branches afresh. Do not mutate existing manuscript, research, private, Lean, replication or confidential artifacts; any public export remains a separate reviewed repository operation. Port only package-agnostic release policy and evidence adapter behaviour.

## Safe failure/recovery runbooks

### Offline candidate blocked

Keep raw evidence and logs in quarantined local output; report exact gate IDs, source/policy hashes and fix instructions. Fix in a new commit, rerun gates and seal a **new** candidate. Do not patch a sealed manifest or test expectation to make the old candidate pass.

### TestPyPI transient failure

Query remote index. If both exact bytes already exist, mark verified; if neither exists, bounded retry with same local files; if one exists, reconcile partial state and upload only missing files if safe and tool permits, followed by full readback; if any hash conflicts, stop and require investigation. Never use a blind `--skip-existing` to hide conflicts.

### Candidate artifact lost/expired

No production job may rebuild under a prior `candidate_id`; mark `INCOMPLETE` and produce a fresh build/candidate approval path. If artifact remains present in a trusted immutable store with exact recorded hash, re-download and verify it.

### Production partial upload

Fail workflow and create an incident receipt; inspect PyPI exact filenames/hashes before any subsequent action. Publication cannot be rolled back by replacing a version; consider a new corrected version or yank under human authority. No silent continuation.

### Template sync conflicts

Abort before applying any writes on non-clean worktree, unsafe hook, missing template pin or unresolved conflict. Save diff and plan; apply through a clean branch and review. Reject `.rej` and merge markers before commit. Do not rewrite `.copier-answers.yml` manually.

## Operational acceptance

Each pilot yields a manifest with source/tag/environment/policy, gate-by-gate results, archive inventories, wheel and sdist smoke logs, sealed hash set, independent verifier outcome, optional stage readback and an explicit publication decision. A pilot “done” label with no installation evidence is not a completed release migration.

## Design references

- Copier update contract: https://copier.readthedocs.io/en/stable/updating/
- Python package distribution flow: https://packaging.python.org/en/latest/flow/

<!-- END SOURCE -->
