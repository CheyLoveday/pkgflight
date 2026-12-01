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
