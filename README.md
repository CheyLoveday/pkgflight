# PkgFlight development workspace

PkgFlight is being developed to qualify pure-Python packages and carry the same verified distribution files through protected publication. The current local build provides read-only repository inspection and configuration diagnostics.

```sh
python -m pip install .
pkgflight --version
python -m pkgflight --version
pkgflight inspect --repo path/to/project --format json
pkgflight doctor --repo path/to/project --format json
```

`inspect` reads metadata and Git facts. `doctor` also validates `pkgflight.toml` and reports the policy digests. Both report static findings and leave release qualification pending.

## Start here

- [Current development receipts](registers/DEVELOPMENT_STATUS.md), [implementation plan](IMPLEMENTATION_PLAN.md) and [development contract](registers/CONTRACT_FREEZE.md).
- [Original design bundle](docs/design/PkgFlight_Dev_Bundle_20261104/README.md). Read the [product contract](docs/design/PkgFlight_Dev_Bundle_20261104/spec/01_PRODUCT_CONTRACT.md) for scope and the [architecture](docs/design/PkgFlight_Dev_Bundle_20261104/spec/02_ARCHITECTURE.md) for proposed code boundaries.
- [Wave checkpoints](docs/design/PkgFlight_Dev_Bundle_20261104/WAVES.md), [task tickets](docs/design/PkgFlight_Dev_Bundle_20261104/TASK_INDEX.md), and [acceptance tests](docs/design/PkgFlight_Dev_Bundle_20261104/ACCEPTANCE_TRACEABILITY.md).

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
