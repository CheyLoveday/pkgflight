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
