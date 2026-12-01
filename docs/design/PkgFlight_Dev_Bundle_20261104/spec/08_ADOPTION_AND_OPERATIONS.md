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
