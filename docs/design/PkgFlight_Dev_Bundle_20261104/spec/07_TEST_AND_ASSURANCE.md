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
