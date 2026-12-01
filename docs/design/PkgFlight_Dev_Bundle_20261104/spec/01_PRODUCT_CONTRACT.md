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
