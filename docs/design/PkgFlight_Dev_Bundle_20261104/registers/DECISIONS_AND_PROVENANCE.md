# Decision, provenance and uncertainty register

## Recovered historical agreements (not current implementation observations)

| ID | Decision / record | Basis |
|---|---|---|
| H01 | Project name **PkgFlight** adopted 24 September 2026, replacing the earlier Overdog Package Factory / `pkgfactory` naming. | Prior project conversation |
| H02 | Python distribution, import and CLI identity `pkgflight`; project config `pkgflight.toml`. | Prior PkgFlight discussion |
| H03 | Original single-file canonical specification titled `pkgflight_canonical_specification.md` requested and delivered on 24 September 2026. | Prior project conversation; original artifact bytes not available to this bundle |
| H04 | Scope included project generation, conformance doctor, deterministic release gates, hashed evidence, reproducible release candidates, GitHub Actions/PyPI Trusted Publishing and protected human publication. | Prior design discussion |
| H05 | Copier template; first adopters `eprocesses`, followed by ExactCIs. | Prior design discussion |
| H06 | At the 24 September handover, `eprocesses` had an identified `0.1.0` qualification/publication target. | Earlier project notes; must revalidate current source and registry state |
| H07 | User later described `pkgflight` as a published PyPI package in CV material. | User-supplied historical claim; not independent PyPI/index verification |
| H08 | On 4 November 2026, no accessible `CheyLoveday/pkgflight` or `overdog-package-factory` GitHub repo or verified current release/CI receipts were recovered. | Connected GitHub and project file searches; visibility limits apply |

## Explicit consolidating design choices (new to this bundle unless proven otherwise)

| ID | Decision | Rationale and revisit rule |
|---|---|---|
| D01 | v1 targets pure Python one-dist repositories only; binary wheels deferred. | Avoid unverified platform-specific gates; future ADR required |
| D02 | `argparse` and stdlib-first functional core, plus PyPA `packaging`; Copier optional extra. | Minimal import/runtime attack surface |
| D03 | CLI baseline commands `inspect`, `doctor`, `plan`, `check`, `candidate`, `verify`, `report`, `init`, `adopt`, `sync`; no local publish. | Explicit trust boundaries and manageable MVP |
| D04 | Static pyproject version required for initial profile; dynamic versions need explicit future adapter and tests. | Unambiguous source↔artifact identity |
| D05 | Python 3.11–3.13 initial self-test matrix; further versions only when exercised. | No unverified support claims |
| D06 | `pkgflight-json-v1` strict canonical JSON and SHA-256 content IDs, no claims of signatures. | Reproducible offline verification |
| D07 | G00–G15 minimum gate registry and deterministic outcomes with non-optional security minima. | Fail-closed qualification, clear status |
| D08 | No production publishing from unprotected PR/test jobs; separate protected workflow and OIDC jobs. | Separation of untrusted execution and authority |
| D09 | A single build is promoted byte-identically from staging to production; no later rebuild. | Prevent time-of-check/time-of-use substitution |
| D10 | `init`/`adopt`/`sync` are dry-run by default and never auto-merge. | Prevent destructive project changes |
| D11 | Staging live-index tests use disposable packages and require separate authorisation. | Avoid irreversible pollution and false live status |
| D12 | One bounded implementation ticket per PR/agent wave; release operations outside normal task completion. | Reviewability and explicit approval |

## Unresolved facts — W00 must establish

- Which actual GitHub account/repository/branch contains PkgFlight code, if any; whether a package was published, and exact PyPI project/version if so.
- Whether the original `pkgflight_canonical_specification.md` is locally available and contains commitments not captured here.
- What already exists in source: tests, CLI, templates, CI workflows, tags, publishing setup and any migration receipts.
- Latest source state and public package versions of `eprocesses` and ExactCIs.
- Which Python/interpreter/platform combinations are already supported and should be preserved.

If the repository is later found, **do not overwrite implemented compatible interfaces by treating this reconstruction as fact**. W00 creates an ADR reconciliation report comparing existing contracts against this bundle; apply changes only after explicit technical sign-off.

## Verified external technical sources (consulted 4 Nov 2026)

- PyPI Trusted Publishers: https://docs.pypi.org/trusted-publishers/
- GitHub Actions release guide: https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/
- PyPI PEP 740 attestations: https://docs.pypi.org/attestations/
- PyPA `build` default wheel-from-sdist: https://build.pypa.io/en/latest/how-to/basic-usage.html
- Python packaging flow: https://packaging.python.org/en/latest/flow/
- Copier updating and safe conflicts: https://copier.readthedocs.io/en/stable/updating/
- Copier October 2026 release/security changes: https://copier.readthedocs.io/en/stable/changelog/

These links support the *technology choices*, not claims that PkgFlight has implemented them. Pin actual dependencies and GitHub Actions SHAs at implementation, not in this static design bundle.
