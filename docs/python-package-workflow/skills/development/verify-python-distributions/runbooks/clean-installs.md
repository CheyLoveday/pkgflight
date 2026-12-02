# Run independent wheel and sdist installs

1. For each required cell, select the exact artifact and a fresh virtual environment. Clear inherited import and pip configuration. Use a working directory outside the checkout and any directories that shadow the expected imports. Use absolute file paths. Bind both lanes to the same candidate digests when claiming that one pure wheel and sdist passed across a matrix.
2. Install the wheel in one environment and the `.tar.gz` source distribution in another. Use the selected tool versions and dependency inputs. An sdist install may build a wheel and needs the backend requirements as well as runtime dependencies. Preserve normal build isolation unless the release contract explicitly selects and verifies a different environment.
3. Check installed distribution metadata, import origin and the public surface, such as a meaningful API call and the console script. Check required resources through installed package APIs. Run `pip check` when dependency consistency is part of the claim. Record install and smoke exit codes and per-step results. Test a legitimate passing case and a missing step, entry point or resource as appropriate.

## POSIX example for one Python cell

Start with a fresh `RUN_DIR` outside source, export the selected interpreter as `PYTHON`, and set absolute `WHEEL`, `SDIST` and `WHEELHOUSE` paths. Replace the example names and checks with the project's contract. This example uses a vetted local wheelhouse with all required build and runtime dependencies. The underlying command was reviewed against pip 24.0 build-environment code on 2 December 2026. On Windows use the resolved venv `Scripts` paths and its corresponding pip configuration. [pip install](https://pip.pypa.io/en/stable/cli/pip_install/) · [pip 24.0 isolated build dependency installation](https://github.com/pypa/pip/blob/24.0/src/pip/_internal/build_env.py) · [Python 3.12 venv](https://docs.python.org/3.12/library/venv.html)

```sh
(
  set -eu
  cd "$RUN_DIR"
  unset PYTHONPATH PYTHONHOME
  export PIP_CONFIG_FILE=/dev/null
  "$PYTHON" -m venv wheel-env
  "$PYTHON" -m venv sdist-env
  ./wheel-env/bin/python -m pip install --no-cache-dir --no-index --find-links "$WHEELHOUSE" "$WHEEL"
  ./sdist-env/bin/python -m pip install --no-cache-dir --no-index --find-links "$WHEELHOUSE" "$SDIST"
  for installed in wheel-env sdist-env; do
    "./$installed/bin/python" -m pip check
    "./$installed/bin/python" -I -c '
from importlib.metadata import version
from pathlib import Path
import sys
import pkg_demo

assert version("pkg-demo") == "0.1.0"
assert Path(pkg_demo.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert pkg_demo.message() == "ready"
'
    "./$installed/bin/pkg-demo" --version
  done
)
```

Check that the CLI returns the expected output and record each actual result. A sample run on one interpreter covers that interpreter and platform. An installed arithmetic or scientific smoke check establishes only its exercised behaviour and fixture.
