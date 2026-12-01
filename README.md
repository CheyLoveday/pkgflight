# PkgFlight development workspace

PkgFlight is a proposed tool for qualifying pure-Python packages and carrying the same verified distribution files through protected publication. This workspace contains the development design and implementation plan. The source repository and release history are still unverified.

## Start here

- [Implementation plan and current status](IMPLEMENTATION_PLAN.md). Start with W00 and establish source authority.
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
