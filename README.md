# PkgFlight development workspace

PkgFlight is being developed to qualify pure-Python packages and carry the same verified distribution files through protected publication. The W03 implementation adds reviewable source-check plans and reports to the installed inspection CLI.

```sh
python -m pip install .
pkgflight --version
python -m pkgflight --version
pkgflight inspect --repo path/to/project --format json
pkgflight doctor --repo path/to/project --format json
```

`inspect` reads metadata and Git facts. `doctor` also validates `pkgflight.toml` and reports the policy digests. Both report static findings and leave release qualification pending.

`plan` writes a reviewable source-check plan. Review its commands and use the emitted SHA-256 value as `--plan-digest` when running `check`. Choose physical output paths outside the project. For a directory reached through a system alias such as macOS `/tmp`, use its physical path.

```sh
pkgflight plan --repo path/to/project --output pkgflight-plan.json
pkgflight check --repo path/to/project --plan pkgflight-plan.json \
  --plan-digest "$reviewed_plan_digest" --output pkgflight-check --format json
```

Install `pkgflight[candidate]` to run the pinned build frontend. Seal a candidate with the reviewed plan, a trusted local wheelhouse, and a fresh destination.

```sh
pkgflight candidate --repo . --plan pkgflight-plan.json \
  --plan-digest "$reviewed_plan_digest" --wheelhouse /physical/path/to/wheels \
  --output pkgflight-candidate --format json
```

The candidate uses the current interpreter by default. For a policy with multiple Python versions, repeat `--python /path/to/python` for every declared cell. Supply `--repository` if the local Git origin is unavailable or is not a credential-free HTTPS locator. The output's `run.json` records completed phases and any interruption. The candidate manifest appears after the prepared bundle passes independent verification.

```sh
pkgflight verify --candidate pkgflight-candidate --format json
```

The verifier recomputes raw hashes and reads the bound receipts offline. Use `--expected-id` when an independently trusted candidate ID is available. A missing receipt returns exit 4, a negative gate returns exit 2, and altered evidence returns exit 5.

```sh
pkgflight report --candidate pkgflight-candidate --format json
```

The report verifies the candidate before replaying lifecycle receipts. It shows the publication substate and the evidence used for it. GitHub approvals and registry observations require separate verification by their respective providers.

`check` runs approved argv in a fresh copy of the reviewed Git commit for each command. It uses the caller's installed tool environment and writes `check.json` with source-phase evidence. Run only code you trust. The local runner bounds processes and output while relying on the host for filesystem and network isolation.

## Start here

- [Current development receipts](registers/DEVELOPMENT_STATUS.md), [implementation plan](IMPLEMENTATION_PLAN.md) and [development contract](registers/CONTRACT_FREEZE.md).
- [Original design bundle](docs/design/PkgFlight_Dev_Bundle_20261104/README.md). Read the [product contract](docs/design/PkgFlight_Dev_Bundle_20261104/spec/01_PRODUCT_CONTRACT.md) for scope and the [architecture](docs/design/PkgFlight_Dev_Bundle_20261104/spec/02_ARCHITECTURE.md) for proposed code boundaries.
- [Wave checkpoints](docs/design/PkgFlight_Dev_Bundle_20261104/WAVES.md), [task tickets](docs/design/PkgFlight_Dev_Bundle_20261104/TASK_INDEX.md), and [acceptance tests](docs/design/PkgFlight_Dev_Bundle_20261104/ACCEPTANCE_TRACEABILITY.md).
- [Reusable Python package workflow](docs/python-package-workflow/README.md), with the PkgFlight retrospective, an ODskills-style skill set and runbooks.

## Workspace layout

| Path | Contents |
| --- | --- |
| [`PkgFlight_Dev_Bundle_20261104.zip`](PkgFlight_Dev_Bundle_20261104.zip) | Original archive |
| [`docs/design/PkgFlight_Dev_Bundle_20261104/`](docs/design/PkgFlight_Dev_Bundle_20261104/README.md) | Byte-for-byte extraction with specs, contracts, examples, tickets, registers and the bundle validator |
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | Local execution plan, intake findings and the next W00 ticket |

Run the bundle validator from the workspace root with Python 3.11 or newer. Install `jsonschema` in the validation environment for full schema validation.

```sh
python3 docs/design/PkgFlight_Dev_Bundle_20261104/tools/validate_bundle.py
```
