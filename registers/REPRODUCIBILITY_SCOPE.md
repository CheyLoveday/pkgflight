# Rebuild experiment scope

PF-W04-T05 runs two independent builds of the same clean Git commit in new
scratch locations. The result records the Git tree and reviewed source identity,
exact Python, platform, frontend, pip, backend, zlib version, wheelhouse hashes
and the fixed environment settings. Each build invokes the PEP 517 frontend once.
Compare within one job with equivalent tool and environment settings.

The positive fixture uses the checked-in `good-pure` source and a test-only
configuration with Flit Core 3.12.0, build 1.3.0 and
`SOURCE_DATE_EPOCH=1700000000`. CI runs the experiment on Ubuntu 24.04 with
CPython 3.11.13, 3.12.3 and 3.13.13. The PyPI wheel hash for the Flit backend is
pinned in the CI inputs. The test logs each observed wheel and sdist SHA-256.

The separate negative fixture uses setuptools 80.9.0 and embeds the scratch
source path in a generated file. Its two builds succeed. The comparison names
the changed members, and their different bytes clear the reproducibility flag.
Changes in member attributes, archive headers and member order are reported
where observed. If raw bytes differ with equal observed inventory and metadata,
the result records a container encoding change.

This result applies only to the observed source, environment and artifact bytes.
Installation and candidate qualification use their own required evidence.

## Reproduce the experiment

Run from the repository root with the CI wheelhouse and tool environment.

```sh
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PKGFLIGHT_TEST_WHEELHOUSE=/path/to/pinned/wheels \
  python -m pytest -q tests/integration/test_reproducibility.py
```

Reviewed on 1 December 2026. Flit Core 3.12.0 applies the epoch to the wheel and
both the gzip header and member times in the source distribution.
See the [pinned wheel implementation](https://github.com/pypa/flit/blob/3.12.0/flit_core/flit_core/wheel.py),
[pinned sdist implementation](https://raw.githubusercontent.com/pypa/flit/3.12.0/flit_core/flit_core/sdist.py)
and the [hash-pinned CI inputs](../tests/requirements-ci.txt).
