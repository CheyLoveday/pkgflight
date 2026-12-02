# Build a wheel from the source distribution

1. Pin the source revision or archive and prepare a fresh trusted working tree. Account for submodules, generated files and VCS-derived versions if the chosen backend depends on them. Put outputs and logs in new locations outside that tree. Keep tracked or user-owned changes in the original checkout.
2. Choose the runner, Python, build frontend, backend and supported dependency inputs. Verify tool versions, the isolation defaults, the backend installation path and the meaning of any build flags. State what code can run, what network and filesystem access it has and how timeout and interruption are handled. A build venv isolates Python dependencies. Host or runner controls govern its privileges and network access.
3. Run the frontend. This POSIX example assumes a trusted pure-Python source tree, a selected interpreter with `build` installed, an empty output location and a separately trusted local wheelhouse. Start in a clean execution environment without inherited pip settings. Supply absolute paths.

   ```sh
   PIP_CONFIG_FILE=/dev/null PIP_NO_INDEX=1 PIP_FIND_LINKS="$WHEELHOUSE" \
     "$BUILD_PYTHON" -m build --outdir "$DIST_DIR" "$SOURCE_DIR"
   ```

   Default PyPA `build` creates the sdist, then builds the wheel from the unpacked sdist. Passing both explicit `--sdist` and `--wheel` selectors builds the two formats from the source tree. The example uses pip's local links for dependency resolution. An offline guarantee also requires controlled egress and review of direct URL requirements and backend effects. [Build 1.6.1 process](https://build.pypa.io/en/stable/explanation/how-it-works.html) · [Build 1.3.0 CLI source](https://github.com/pypa/build/blob/1.3.0/src/build/__main__.py) · [pip local links and index options](https://pip.pypa.io/en/stable/cli/pip_install/)
4. Inventory the new outputs against the contract. For this example require one `.tar.gz` sdist and one `.whl`, record their filenames, lengths and SHA-256 over each whole file, and preserve logs. Record actual exit, source identity, runner/Python/frontend/backend versions and dependency provenance. A failed, disturbed or incomplete build stays failed or incomplete. A later attempt gets a fresh output location.

The build checks the files it produced. Archive contents, metadata and installed behaviour are checked in the verification step. The cited frontend behaviours were reviewed on 2 December 2026. Verify the version selected by the project before adapting the command.
