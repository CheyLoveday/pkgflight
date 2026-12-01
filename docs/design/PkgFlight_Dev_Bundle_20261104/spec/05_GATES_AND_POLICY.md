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

See [`../gates.csv`](../gates.csv) for the machine-readable registry. Gate `G14` cannot be fulfilled solely by an untrusted local JSON file saying `approved:true`; approval is witnessed by the protected GitHub environment or equivalent independently controlled authority.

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
