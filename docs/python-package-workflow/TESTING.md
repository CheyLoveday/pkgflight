# Python packaging skill pilot checks

## Cases for fresh evaluation

The [discovery prompts](tests/discovery/prompts.json) include an activation and a nearby non-trigger for each skill in ODskills' fixture format. Give a fresh evaluator only the user request, exact skill folder and minimum raw inputs. Keep the expected evidence below with the assessor. Exercise external effects with disposable fixtures and separately approved authority.

| Skill | Positive case and expected output | Adverse control and expected outcome |
| --- | --- | --- |
| `define-python-package-contract` | An existing CLI has different distribution and import names. The contract preserves both identities, the declared support and the installed command. | A dynamic version cannot be resolved statically. Preserve it as unresolved with its provider and a planned build check. |
| `build-python-distributions` | A trusted `src/` fixture yields an sdist and a wheel built from that sdist, both in a fresh output with complete file identities. | An incomplete output, failed hook or unapproved source yields no successful build receipt. |
| `verify-python-distributions` | Each exact artifact installs into a separate clean environment. The API, CLI and a required resource work from outside the source tree. | A wheel and sdist with a missing required resource may build and install. Archive and installed-use qualification must catch it. A skipped install is unrun. |
| `seal-python-release-candidate` | A reviewer with a separately supplied candidate ID replays verification from the retained bundle. | File bytes change after verification or evidence disappears. The candidate cannot advance on the old receipt. |
| `publish-python-distributions` | The workflow attempts upload of exactly the approved set to the approved test target and records provider responses. | Missing publisher or wrong environment stops before upload. If a timeout obscures the outcome, reconcile the files before deciding on another attempt. |
| `verify-python-index-release` | Each exact-version download agrees with the independently supplied expected filename, digest and length and with available registry SHA-256. | A missing sdist, stale version, conflicting listed digest or altered download prevents a verified readback. |

## Execution record

Checks ran on 2 December 2026 on macOS arm64 with CPython 3.12.3.

### Skill structure and projection

- The installed ODskills `skill-tester/scripts/check_skill.py --json` passed for all six entrypoints with PyYAML 6.0.3. `link-management/scripts/check_links.py --root <PkgFlight> --json README.md docs/python-package-workflow` passed with markdown-it-py 3.0.0.
- Tested adoption in a scratch archive of `odskills-public` at `70ca9ab898fa8b1de9f9bafdde144d53c43dcf65`. Copied the six package folders into its canonical tree and appended twelve discovery fixtures to its case list. `python3 tools/build_catalogue.py`, `python3 tools/validate_library.py` and `python3 tools/build_catalogue.py --check` passed. The validator accepted the resulting library of 24 skills with its discovery cases. [Discovery fixtures](tests/discovery/prompts.json)
- Two fresh `python3 tools/build_plugin.py --output <new-scratch-path>` runs and `python3 tools/build_plugin.py --output <first-output> --check` passed. `diff -qr` found the two 106-file outputs byte-identical. The projection preserved every file and recorded SHA-256 from the six drafts. Scratch version `0.1.0-experimental.h1dc13d31cae6`.

### Build and installed-use commands

Ran the POSIX shell blocks on an owned `pkg-demo` fixture with `build` 1.3.0, setuptools 80.9.0, pip 24.0, Twine 6.1.0 and the existing local CI wheelhouse. The setuptools wheel matched its pinned hash. Both completed builds logged the wheel-from-sdist path. [Isolated build runbook](skills/development/build-python-distributions/runbooks/isolated-build.md) · [Clean installs runbook](skills/development/verify-python-distributions/runbooks/clean-installs.md)

| Fixture | Observed outcome |
| --- | --- |
| Complete, with `status.txt` in the package | Build, `twine check --strict`, separate installs, `pip check`, version and import origin, resource read and both installed CLI invocations passed. |
| Same fixture with `status.txt` omitted | Build, strict Twine check and both installs succeeded. The resource was absent in both archives. Each installed resource call failed with `FileNotFoundError`. |
| Build requirement absent from the local wheelhouse | The isolated build exited 1 and produced neither file. |

Build and install logs are retained in `/private/tmp/pkgflight-workflow-smoke.3zjf1c5_` for this session.

### PkgFlight replay and remaining scope

`python3 -m pytest -q` on six selected tests from a fresh archive of `ef36f559932f45f98fc8264d4fb02248c809bcfb` passed in 39.73 seconds. The cases covered one real wheel-from-sdist build, a metadata mismatch with valid `RECORD`, separate installed checks, offline candidate mutation refusal, loopback staging reconciliation, and exact-download readback with missing, stale and changed results. The replay used the local CI wheelhouse. [PkgFlight development receipts](../../registers/DEVELOPMENT_STATUS.md)

Fresh-agent skill discovery and application are `NOT_RUN`. The scratch projection was checked as files. Provider publication and readback were exercised with loopback fixtures in the replay. The reusable live workflow, other operating systems, and native-wheel matrices remain outside this pilot's evidence.
