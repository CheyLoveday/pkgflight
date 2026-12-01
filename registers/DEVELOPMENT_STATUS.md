# PkgFlight development receipts

Local development uses `main` in this repository. The original design bundle and AGY inventory are dated evidence. Use Git history to resolve the full introducing SHA for each local checkpoint. Remote CI, protected registry operations and human release sign-off remain open.

## W00 — Local development baseline

| Ticket | Local evidence |
| --- | --- |
| PF-W00-T01 | Baseline commit `abf44ae42395828f6779c9b3af65b11950d4fe5c`. Verified the 92 archive members against staged Git blobs, preserving original line endings. The earlier independent agent review and historical access limits are recorded in [the intake evidence](BASELINE_SOURCE.md). The maintainer's instruction to proceed resolved the local source-target decision. |
| PF-W00-T02 | Commit `38b38e7`. A Python check enumerated the baseline Git tree, verified the six reconciliation dispositions have specification links, and confirmed the unavailable original is marked explicitly. [Reconciliation](RECONCILIATION.md) |
| PF-W00-T03 | Commits `02e3010` and `0811a41`. Python 3.12.3, jsonschema 4.20.0 and packaging 25.0 checked the four schema identifiers, 16 gate IDs, release tag and environment names. The closed schema rejected separate `allow_publish=true` and `require_human_approval=false` mutations. The candidate-gate schema change needed in W05 is recorded in [ADR 0002](ADR-0002.md). |

The T02 and T03 checks used the baseline Git tree and archived schema as independent inputs. Author review only.

## PF-W01-T01 — Installable starter package

Development version `0.1.0.dev0`. The release version comes from `pyproject.toml`. The private development licence reserves rights during local work.

| Check | Observed result |
| --- | --- |
| `python3 -m build --outdir "$dist"` with `PIP_NO_INDEX=1` and the explicit local wheelhouse | Exit 0, isolated setuptools 80.9.0 sdist and pure-Python wheel derived from that sdist. |
| `python3 tests/smoke/installed_artifacts.py "$dist" "$wheelhouse"` | Exit 0. Wheel and sdist installed separately with package index access disabled. Both entry points matched installed metadata outside the source checkout. Base import required no Copier or build/test tooling. Invoking `init` without the template extra returned `DEPENDENCY_MISSING`, exit 4, with no files generated. |
| `python3 -m twine check --strict "$dist"/*` and separate ZIP/tar member checks | Exit 0 for both distributions. Confirmed licence present and intake materials, registers, test fixtures and caches absent. |

Test environment was macOS arm64, Python 3.12.3, build 1.3.0, setuptools 80.9.0, packaging 25.0 and Twine 6.1.0. Used the wheelhouse only after retrieving the pinned public dependencies. Author-reviewed. Hosted CI and Copier execution belong to later tickets.

Platform references read 1 December 2026. Metadata uses the static project version, PEP 639 licence metadata and an installed console script. Setuptools uses explicit src discovery and manifest exclusions. The installed build 1.3.0 implementation was inspected for its default wheel-from-sdist and isolated build backend installation. Clean install uses platform venv scripts and pip with local links and `--no-index`. Subprocess smoke checks use explicit timeouts and disposable environments. [PyPA project metadata](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) · [Setuptools distribution contents](https://setuptools.pypa.io/en/stable/userguide/miscellaneous.html) · [PyPA build](https://build.pypa.io/en/stable/how-to/basic-usage.html) · [Python venv](https://docs.python.org/3.12/library/venv.html) · [pip install options](https://pip.pypa.io/en/stable/cli/pip_install/) · [Python subprocess](https://docs.python.org/3.11/library/subprocess.html)

## PF-W01-T02 — Immutable domain types

`PYTHONPATH=src python3 -m pytest -q tests/unit/test_types.py` exited 0 with 26 passed on Python 3.12.3, pytest 9.1.1 and packaging 25.0. Checked JSON round trips against the archived synthetic config and candidate, immutability of nested values, closed gate/decision statuses and schema versions, lexical path identity and invalid transitions. Author review used independently declared name, version and path expectations. [Domain types](../src/pkgflight/types.py) · [Tests](../tests/unit/test_types.py)

The public CLI remains the W01 interface. The records in `pkgflight.types` are shared implementation contracts. Their projections are versioned. Repository config validation and verification of physical candidate bytes remain separate later steps. Name validation uses `canonicalize_name(..., validate=True)` and versions use `Version`. Both signatures were checked against installed packaging 25.0 on 1 December 2026. [PyPA utility API](https://packaging.pypa.io/en/stable/utils.html)

## PF-W01-T03 — CLI routing and exit codes

`PYTHONPATH=src python3 -m pytest -q tests/unit` exited 0 with 40 passed on Python 3.12.3 and pytest 9.1.1. The hand-written help snapshot and JSON envelope exercise the public parser. Adverse cases cover invalid options and commands, unsafe and unwritable output, ambiguous template flags and unexpected or invalid service stdout. Services that have no implementation emit a typed refusal. [CLI](../src/pkgflight/cli.py) · [Tests](../tests/unit/test_cli_contract.py)

Platform references read 1 December 2026. Python 3.11 argparse supports strict option matching, subcommands and mutual exclusion. The custom parser maps its input errors to exit 3 and preserves argparse's successful help path. [Python argparse](https://docs.python.org/3.11/library/argparse.html)
