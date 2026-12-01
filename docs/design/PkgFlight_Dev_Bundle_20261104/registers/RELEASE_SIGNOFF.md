# Global release-governance and completion checklist

This document governs **release authorisation**, separately from implementation task completion. Its checkbox state is deliberately unchecked: a design bundle cannot assert that PkgFlight, `eprocesses` or ExactCIs has passed live qualification.

## A. Source and policy lock

- [ ] Actual repository, owner, exact Git SHA, clean worktree and tag object independently resolved.
- [ ] Stable source package identity and version match exact release intent and public registry state.
- [ ] Config and policy schema revisions pinned, reviewed, digest-bound; no mandatory gate disabled.
- [ ] Protected branch/tag rules and full SHA-pinned CI actions reviewed.
- [ ] Dependencies and build backend versions recorded and compatible with declared interpreter matrix.

## B. Candidate correctness

- [ ] All mandatory G00–G12 gates have independent executable evidence and exact source binding.
- [ ] One isolated build emitted complete sdist and wheel exactly once.
- [ ] Archive inspection recorded traversal/unsafe content/missing runtime files and accepted.
- [ ] Wheel and sdist installed separately in clean envs and smoke tested with source root absent.
- [ ] Supported interpreter/extra/environment matrix has recorded passing receipts for every advertised cell.
- [ ] Manifest canonical ID, raw artifacts and policy digests independently rehashed in a second environment.
- [ ] Tamper fixture suite rejects altered artifacts, policy, gates, source hashes and missing evidence.
- [ ] No leaked secrets, private content, local paths or unreviewed generated output in distribution.

## C. TestPyPI proof

- [ ] Exact candidate is authorised for staging and correct Trusted Publisher is registered.
- [ ] Isolated staging job receives only TestPyPI authority, never production authority.
- [ ] Both wheel and sdist are observed on TestPyPI for the exact intended version.
- [ ] Both TestPyPI downloads rehash to sealed candidate SHA-256 (G13).
- [ ] Test-install performed without uncontrolled multi-index dependency resolution.
- [ ] Partial/429/auth/visibility failure cases have bounded recovery and no false success.

## D. Production authority — **independently controlled**

- [ ] Protected `pypi` GitHub environment has required human reviewers and restricted refs.
- [ ] Actual approver saw candidate ID, SHA-256 files, source/tag and TestPyPI witness.
- [ ] Production job cannot check out or execute untrusted candidate source; it downloads the sealed files.
- [ ] Production job re-verifies same exact candidate without rebuilding.
- [ ] OIDC `id-token: write` granted only in isolated protected publish job; no long-lived API token present.
- [ ] Explicit approval exists **for this exact candidate**, not another source revision.

## E. Registry reconciliation and claims

- [ ] Exact PyPI project identity, version and both filenames observed independently.
- [ ] Production file downloads hash-identical to candidate (G15).
- [ ] Publication/attestation records include only authentic observed claims.
- [ ] No stage/production success label exists while upload is partial, conflicting or pending index visibility.
- [ ] User documentation, badges and changelog describe achieved states, not planned states.
- [ ] A release-incident plan exists for irreversible PyPI filename/version mistakes.

## GO/HOLD logic

`GO` is a human decision **after** A–D; `RECONCILED/PUBLISHED` is a separately observed external fact **after** E. A `GO` does not imply that upload occurred. Any single mandatory unanswered or failed checkbox means `HOLD`, not `GO with notes`. The final release decision records reviewer, SHA, scope, precise version, time, receipts and action taken.
