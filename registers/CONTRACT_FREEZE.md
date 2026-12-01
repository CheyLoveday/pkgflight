# PF-W00-T03 — Development contract freeze

**Effective 1 December 2026.** Canonical local implementation checkout is this PkgFlight repository on `main`. The maintainer's instruction to continue from the checked W00 status covers development. The maintainer subsequently selected private `CheyLoveday/pkgflight` as the GitHub origin. Production approval is external to code, granted against a specific candidate and separate from development. [Source reconciliation](RECONCILIATION.md) · [ADR 0002](ADR-0002.md)

| Contract | Frozen choice |
| --- | --- |
| Scope | One pure-Python PEP 517/518/621 distribution per repository, with static project metadata. Binary extension builds, dynamic versions, automatic publishing and changes to adopter scientific semantics are outside v1. |
| Identity and version | `pkgflight` distribution, import and CLI. `pkgflight.toml` is the configuration file. The single release version comes from `[project].version` in `pyproject.toml`. Installed version reporting reads distribution metadata. Release tags use `v{version}`. Start with local development version `0.1.0.dev0`. |
| Interpreter | Metadata floor Python 3.11. Initial qualification targets are Ubuntu CPython 3.11, 3.12 and 3.13. Report actual tested cells with their receipts. |
| CLI | `inspect`, `doctor`, `plan`, `check`, `candidate`, `verify`, `report`, `init`, `adopt`, `sync`. Exit codes `0` (success), `2` (policy refusal), `3` (invalid CLI/config/schema version), `4` (incomplete execution), `5` (invalid evidence), `6` (forbidden operation). JSON output has a versioned envelope. Command grammar follows the design with the explicit template flags in ADR 0002. |
| Versioned formats | `pkgflight-config/v1`, `pkgflight-gate/v1`, `pkgflight-candidate/v1`, `pkgflight-publication/v1`, with canonical subject encoding `pkgflight-json-v1`. The proposed schemas and their examples remain byte-preserved in the bundle. |
| Gates and profiles | Stable G00–G15. `inspection-only` covers G00–G03. `pure-python` requires G00–G04 for source checks and G00–G12 for offline qualification, then adds G13 for staging and G14–G15 for production. Required gate minima are enforced by product policy. |
| Protected release | Staging environment and index `testpypi`. Production environment and index `pypi`. Separate publisher identities. Human approval and matching TestPyPI file digests precede production. Promote the sealed bytes. Configuration that attempts to enable publication is invalid. |

[Product contract](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/01_PRODUCT_CONTRACT.md) · [CLI contract](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/03_CLI_AND_CONFIG.md) · [Schemas](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/04_EVIDENCE_AND_SCHEMAS.md) · [Gate minima](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/05_GATES_AND_POLICY.md) · [Release authority](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/06_SECURITY_AND_RELEASE.md)

W03 makes command approval explicit with `check --plan-digest`. The argument names the exact reviewed plan bytes reported by `plan`. Source, policy, and planned command changes invalidate the approval. `plan` and `check` support JSON output and report source-phase status.

## W01 scope and checkpoint

| Ticket | Direct write scope |
| --- | --- |
| PF-W01-T01 | `pyproject.toml`, `MANIFEST.in`, `.gitignore`, `README.md`, `LICENSE`, `src/pkgflight/{__init__,__main__,cli}.py` and installed smoke tests under `tests/`. |
| PF-W01-T02 | `src/pkgflight/types.py`, `tests/unit/test_types.py` and direct contract documentation. |
| PF-W01-T03 | `src/pkgflight/cli.py`, the direct service dispatch and CLI contract tests and goldens. |
| PF-W01-T04 | `tests/`, test dependency pins and `.github/workflows/checks.yml`. Source and test jobs use read-only repository permissions. |

Ticket receipts live under `registers/`. The source recovery and reconciliation inputs are committed as `abf44ae42395828f6779c9b3af65b11950d4fe5c` and `38b38e7`. T01 is the next W01 task after committing this freeze. Continue from the task graph and record the tested revision of every checkpoint. [Task graph](../docs/design/PkgFlight_Dev_Bundle_20261104/task_index.json)
