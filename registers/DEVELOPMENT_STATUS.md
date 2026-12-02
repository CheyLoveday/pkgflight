# PkgFlight development receipts

The original design bundle and AGY inventory are dated evidence. Use Git history to resolve the introducing SHA for each checkpoint. [The task execution index](task_index.json) binds W03 through W06 records to reviewed revisions and hosted outcomes. Production publication and human release sign-off remain open.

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

## PF-W01-T04 — Fixtures, goldens and development workflow

The W01 suite passed 43 tests on each of CPython 3.11.13, 3.12.3 and 3.13.13 on macOS arm64. Each environment installed the hash-pinned tools, ran the unit suite, built the wheel from the sdist, installed both artifacts separately, built the good fixture, and observed exit 1 without artifacts for the malformed version fixture. Python 3.13 changed argparse's help spacing. The help check compares the command text after removing display-only spacing. A deliberately changed canonical golden in a disposable copy made its pytest invocation exit 1. `actionlint 1.7.10` exited 0. [Source tests](../tests/unit/) · [Workflow](../.github/workflows/checks.yml)

The workflow targets Ubuntu 24.04 with exact Python patch versions, a 15-minute per-job timeout, no publish environment or OIDC permission, and checkout credential persistence disabled. It uses an explicit public wheelhouse and hash-pinned test dependencies. Read 1 December 2026 and checked against pinned action manifests. [Workflow permissions and timeouts](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Secure use](https://docs.github.com/en/actions/reference/security/secure-use) · [Checkout](https://github.com/actions/checkout/tree/df4cb1c069e1874edd31b4311f1884172cec0e10) · [Setup Python](https://github.com/actions/setup-python/tree/ece7cb06caefa5fff74198d8649806c4678c61a1) · [Python runner manifest](https://github.com/actions/python-versions/blob/main/versions-manifest.json)

Hosted run `46753781349` completed successfully at 21:54 GMT on 1 December 2026. The pushed SHA was `93aa82ae7a0dc0b0c21a51e43c810dc01ef99e6b` on private `CheyLoveday/pkgflight:main`. Jobs on all three Ubuntu interpreter pins passed the source tests, hash-pinned downloads, isolated offline build, wheel/sdist smoke and good/broken fixture control. The inspected Python 3.12 job logged 83 tests and read access for contents and metadata. This was a push event. The explicit fork-PR permission demonstration remains in W07. [Private repository](https://github.com/CheyLoveday/pkgflight) · [Hosted workflow run](https://github.com/CheyLoveday/pkgflight/actions/runs/46753781349)

## PF-W02-T02 — Path safety primitives

`PYTHONPATH=src python -m pytest -q tests/mutations/test_path_safety.py` exited 0 with 12 passed on each of CPython 3.11.13, 3.12.3 and 3.13.13 on macOS arm64. A real temporary filesystem exercised bounded reads, directory and file symlinks, hardlinks, path aliases, traversal, source overwrite refusal and concurrent exclusive report creation. Inventory/CLI integration follows in W02-T04. Archive, verifier and template consumers arrive in their respective waves. [Path helper](../src/pkgflight/paths.py) · [Mutation tests](../tests/mutations/test_path_safety.py)

Read 1 December 2026. Use POSIX directory-relative opens with `O_NOFOLLOW` and check the open inode before reading. Publish new output by an exclusive same-directory link, and use replace only when requested. Keep temporary data inside the selected directory so the publication stays on one filesystem. Unknown filesystems or missing no-follow support cause refusal. Local filesystems were exercised on macOS. Linux hosted checks remain pending. [Python filesystem descriptors and symlink options](https://docs.python.org/3.11/library/os.html#files-and-directories)

## PF-W02-T01 — Non-executing project and Git inventory

`PYTHONPATH=src python -m pytest -q tests/integration/test_inventory.py` exited 0 with six passed on each local Python matrix version. Tests use actual temporary Git repositories and immutable-version source tags. They cover the observed metadata and commit, unchanged Git index, staged and working changes, untracked paths, missing and malformed metadata, wrong tag, tracked symlink and unset import and Git helper canaries. [Inventory](../src/pkgflight/inventory.py) · [Integration tests](../tests/integration/test_inventory.py)

Read 1 December 2026 and exercised with Git 2.47.1 and CPython 3.11–3.13 on macOS. Read the index and cached diff with NUL-delimited output. Compare raw working-tree blob bytes and file modes against index entries without asking Git to run clean filters. Hooks, fsmonitor, optional locks and lazy transport are disabled. The POSIX subprocess reader bounds each command at 10 seconds and 16 MiB of output. Raw tracked-file inspection has an aggregate bound of 2 GiB and its own 10-second verification deadline. The observation refuses unsupported paths or incomplete reads. A configured clean filter or checkout conversion can make raw source bytes differ even if ordinary Git status would report clean. [Git ls-files](https://git-scm.com/docs/git-ls-files) · [Git diff-index](https://git-scm.com/docs/git-diff-index) · [Git attribute filters](https://git-scm.com/docs/gitattributes) · [Python selectors](https://docs.python.org/3.11/library/selectors.html) · [Python TOML parsing](https://docs.python.org/3.11/library/tomllib.html)

## PF-W02-T03 — Closed config and policy digests

`PYTHONPATH=src python -m pytest -q tests` exited 0 with 78 passed on each local matrix interpreter, using hash-pinned tools. Tested the archived schema against the shipped copy, each phase's gate minima, path-confined explicit-config precedence, the distinct raw and resolved policy hashes, and refusal for unknown, duplicate, malformed or authority-bearing input. Versioned gate minima are phase-specific. Declaring later-stage gates in a pure-Python config cannot give the caller any authority to execute that phase.

Each CPython 3.11–3.13 isolated build and separate sdist/wheel install passed again with the schema dependency closure pinned. The installed config reader accepted the archived synthetic example and rejected automatic publication. The base import did not load the schema validator. [Config implementation](../src/pkgflight/config.py) · [Dependency and offline validation decision](ADR-0003.md) · [Pinned test inputs](../tests/requirements-ci.txt)

## PF-W02-T04 — Installed read-only inspection and doctor

The local matrix passed 83 tests per interpreter and successfully installed the freshly built wheel and sdist in separate environments for all three versions. Installed `inspect` and `doctor` ran against a real tagged synthetic Git project. Repeated results matched byte for byte, the import canary stayed absent, a symlink with an unsafe path produced exit 2, and an automatic-publication config produced exit 3. Tests also verified atomic explicit report output, unchanged source files and `--config` precedence. Reports mark release qualification `NOT_RUN`. [CLI integration checks](../tests/integration/test_doctor_inspect.py) · [Installed smoke](../tests/smoke/installed_artifacts.py)

W02 work was pushed as part of the initial private main revision and the W01 hosted workflow exercised it. M1 still requires W03 deterministic source gates. [Wave checkpoints](../docs/design/PkgFlight_Dev_Bundle_20261104/WAVES.md)

The full W02 checkpoint `88007ef063c6cad15493a5aa9c9123f4ded52a40` was independently extracted with `git archive` for a second Python 3.12.3 run. The 83 tests, full bundle validation, wheel/sdist install smoke and strict Twine checks exited 0.

## PF-W08-T01 — Permitted template prototype

Prototyped the declarative pure-Python template in the overlap permitted after W02-T03. `tests/integration/template_prototype.py` passed on macOS with Python 3.12.3, Git 2.47.1 and Copier 9.19.1. It checked a disposable full commit against its fixture tag, rendered the project, recorded the relative source and tag in the answers, installed the generated project in a fresh offline venv and ran its unit test. Five controls refused an unpinned template, a moved tag, a nonempty destination, a traversal input and a template with an executable hook. The hook canary stayed absent. The generated workflow passed `actionlint 1.7.10`. [Prototype](../templates/pure-python/README.md) · [Isolated check](../tests/integration/template_prototype.py)

Read Copier configuration, generation and API documentation on 1 December 2026 and confirmed the pinned local runtime signature: explicit `vcs_ref`, empty trusted template settings, `unsafe=False`, `overwrite=False` and cleanup on error. The scratch-only pin and destination guards belong to the prototype test. The product template distribution, hosted CI, preview/apply and adopter rollout remain pending in the ordered W08 wave. [Copier configuration](https://copier.readthedocs.io/en/latest/configuring/) · [Generation and refs](https://copier.readthedocs.io/en/latest/generating/) · [Copier API](https://copier.readthedocs.io/en/latest/reference/api/)

## PF-W03-T01 — Deterministic gate registry and reducer

All 16 stable IDs have immutable rule metadata and revision 1. The reducer orders observations by gate ID, records missing and dependency-skipped entries, and checks the evidence subject, revision and required flag again when summarising. `PYTHONPATH=src python -m pytest -q tests` passed 96 tests on Python 3.12.3. The new tests include deterministic permutation controls, omissions, duplicates, false warning/skip passes, wrong bindings and explicit advisory policy. [Registry](../src/pkgflight/gates/registry.py) · [Reducer tests](../tests/unit/test_gates.py)

The three hosted Ubuntu jobs passed for W03-T01 at `83b69c99c62d4d2a1f6525cbbdb80b094c6c9db1`. [Draft pull request](https://github.com/CheyLoveday/pkgflight/pull/1) · [Hosted run](https://github.com/CheyLoveday/pkgflight/actions/runs/46754745289)

## PF-W03-T02 — Source-bound qualification gates

`PYTHONPATH=src python -m pytest -q tests` passed 105 tests on local Python 3.12.3. Source evidence has distinct, rehashable receipts for G00–G03, bound to the exact commit/tag and raw/resolved policy digests. Git fixtures demonstrate clean prerelease qualification and refuse moved/missing tags, incompatible interpreter cells, aliases with differing raw spellings, dynamic metadata and forbidden inputs. The target project import canary stayed absent. [Source gates](../src/pkgflight/gates/source.py) · [Synthetic Git fixtures](../tests/integration/test_source_gates.py) · [PyPA normalisation API](https://packaging.pypa.io/en/stable/utils.html)

The three hosted Ubuntu jobs passed for W03-T02 at `ec15a06f8990d959a582049c8105a393749755b8`. [Draft pull request](https://github.com/CheyLoveday/pkgflight/pull/2) · [Hosted run](https://github.com/CheyLoveday/pkgflight/actions/runs/46755413400)

## PF-W03-T03 — Approved, bounded command runner

`PYTHONPATH=src python -m pytest -q tests` passed 112 tests on Python 3.12.3. Real subprocess fixtures cover result/argv binding, literal shell-looking arguments, a poisoned host search path, unavailable tools, signals, independent stdout/stderr caps, timeout and process-group cleanup, and a secret canary. Partial outputs on cap or timeout are dropped. Stable receipts carry digests of redacted output and keep timing outside their identity. [Runner](../src/pkgflight/adapters/runner.py) · [Tests](../tests/integration/test_runner.py)

Reviewed 1 December 2026 against CPython 3.11 POSIX docs and exercised locally on macOS. The runner uses a caller-prepared working directory, fixed trusted executable search and an explicit environment. The default output cap is 256 KiB per stream. Config accepts timeouts from 1 to 3,600 seconds. A timeout or cap terminates the child process group. The adapter assumes trusted approved code. It does not enforce network or filesystem isolation and it cannot contain deliberate process escape. [Subprocess environment and sessions](https://docs.python.org/3.11/library/subprocess.html) · [Signal API](https://docs.python.org/3.11/library/signal.html)

The three hosted Ubuntu jobs passed for W03-T03 at `153382b975f0eb265c6519f7a8126bba1df9c388`. [Draft pull request](https://github.com/CheyLoveday/pkgflight/pull/3) · [Hosted run](https://github.com/CheyLoveday/pkgflight/actions/runs/46756025269)

## PF-W03-T04 — Profile and named command policy

`PYTHONPATH=src python -m pytest -q tests` passed 122 tests on Python 3.12.3. The inspection profile retains G00–G03 and authorises no command execution. Source qualification requires G00–G04, a supported backend and unambiguous declared import layout, and at least one required command. Missing commands and tools stay incomplete. An optional command failure stays visible and requires explicit relaxed warning policy before G04 can pass. [Profile rules](../src/pkgflight/gates/profiles.py) · [Tests](../tests/unit/test_profiles.py)

Reviewed 1 December 2026. Static recognition covers the documented setuptools, Hatchling and Flit backend entry points with corresponding package requirements and no in-tree backend override. This checks source metadata only. W04 handles exact backend/toolchain qualification and built artifact validation. [PEP 517](https://peps.python.org/pep-0517/#in-tree-build-backends) · [Setuptools](https://setuptools.pypa.io/en/stable/build_meta.html) · [Hatch](https://hatch.pypa.io/latest/config/build/) · [Flit](https://flit.pypa.io/en/stable/pyproject_toml.html)

The three hosted Ubuntu jobs passed for W03-T04 at `93a0a6775d35fcd87ebdcd756313cc5169c321a3`. [Draft pull request](https://github.com/CheyLoveday/pkgflight/pull/4) · [Hosted run](https://github.com/CheyLoveday/pkgflight/actions/runs/46756689642)

## PF-W03-T05 — Reviewable plans and source check reports

The public `plan` command writes the exact reviewable plan and reports its digest. `check --plan-digest` validates approval and re-observes source and policy before and after execution. Each command receives a fresh copy of the reviewed commit's raw regular-file blobs. The stable report covers all applicable gates, planned and observed command outcomes, separate timing, and source/policy bindings. `doctor` includes read-only gate evidence when policy is valid. Report reconstruction returns invalid or incomplete decisions for malformed, misbound or missing receipts. Candidate artifacts remain outside the source-check scope. [CLI usage](../README.md) · [Report controls](../tests/integration/test_check_report.py)

Local Python 3.11.13, 3.12.3 and 3.13.13 each passed 127 tests. Isolated Python 3.12.3 builds and separate wheel and sdist installs passed the public inspection, plan, missing-approval and check paths. Strict Twine checks passed both distributions. The archive validator remained green. Golden projection and repeated-run checks cover stable output outside named timing observations. Controls include corrupt gate/command records, missing command receipts, changed source/approval, credential-like arguments and unresolved Git.

Reviewed 1 December 2026 and exercised with local Git 2.47.1 and CPython on macOS. The snapshot reader requests NUL-delimited commit tree records and verifies raw blob bytes without invoking conversion filters or archive export substitutions. Each Git operation is bounded, with up to 64 MiB per blob and 2 GiB total. A failed snapshot yields a typed command error and leaves subsequent checks unrun. Atomic output requires an existing physical writable parent outside the source. The installed smoke normalises the OS-provided temporary directory before writing. [Git tree enumeration](https://git-scm.com/docs/git-ls-tree) · [Git raw objects](https://git-scm.com/docs/git-cat-file) · [Python scratch directories](https://docs.python.org/3.11/library/tempfile.html)

## W03 merge review

PRs 1 through 5 were merged in dependency order on 1 December 2026. The review added controls for an absent Git inventory, lingering command children, trailing-newline values and output refusal before command execution. The final merged revision `fa58549a63efb0c8e97183608fbad30ab24d6d65` passed all three hosted jobs. [Merged W03 workflow](https://github.com/CheyLoveday/pkgflight/actions/runs/46762959371)

## PF-W04-T01 — One isolated build from exact source

The build adapter requires explicit approval and a current qualified source-phase report including G04. The regression test proves a qualified inspection report cannot start a build. The adapter copies the reviewed Git tree, snapshots a trusted wheelhouse, checks exact declared backend pins and invokes the pinned frontend once. The receipt contains interpreter, platform, pip and backend versions, source and wheelhouse identities, argv, environment and artifact hashes. The output directory is claimed exclusively after both files are available. The public candidate command is a later ticket.

On 1 December 2026, the macOS Python 3.11.13 source suite exited 0 with 138 passes using the local CI wheelhouse. The test observed the single actual build invocation, the frontend's wheel-from-sdist path, and wheel and sdist contents. A dirty source, missing approval and an existing destination refused before the build. A real failing setuptools hook returned a nonzero exit and left no artifact output. [Build adapter](../src/pkgflight/adapters/builder.py) · [Build tests](../tests/integration/test_build.py)

Reviewed PyPA's current frontend guide against the installed build 1.3.0 source on 1 December 2026. That version uses isolated environments and pip for PEP 517 requirements, and builds the wheel from the extracted sdist by default. The adapter sets a 120-second default execution deadline, uses an explicit no-index pip environment and limits command output to 2 MiB per stream. The backend and wheelhouse require operator trust. The process environment is credential-free and no-index lookup uses the copied wheelhouse. Backend code still has process-level filesystem and network access. [PyPA build defaults](https://build.pypa.io/en/stable/how-to/basic-usage.html) · [pip index options](https://pip.pypa.io/en/stable/cli/pip_install/#cmdoption-no-index) · [PEP 517](https://peps.python.org/pep-0517/)

## PF-W04-T02 — Bounded archive and RECORD verification

The verifier checks the sealed artifact digest, archive structure, casefolded paths, regular member types, required files and wheel RECORD digests without extracting to disk. Its configured caps apply within hard ceilings of 64 MiB compressed, 256 MiB expanded data, and 20,000 members. Tar stream overhead and retained metadata have separate bounds. The wheel subset uses single-volume classic ZIP with stored or deflated entries and SHA-256, SHA-384 or SHA-512 RECORD hashes. The receipt carries member identifiers, digests and refusal reasons. [Archive verifier](../src/pkgflight/adapters/archives.py)

On 1 December 2026 macOS CPython 3.11.13 passed 13 targeted tests with real built artifacts and synthetic mutation fixtures. Cases include traversal, forbidden paths, duplicate and casefolded entries, symlinks, hardlinks, FIFOs, expansion limits, modified artifacts, forged RECORD sizes and hidden tar trailers. Reviewed the Python 3.11 stream APIs, PKWARE APPNOTE 6.3.10 and PyPA archive formats. [Mutation tests](../tests/mutations/test_archives.py) · [ZIP specification](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) · [Wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) · [Sdist format](https://packaging.python.org/en/latest/specifications/source-distribution-format/)

## PF-W04-T03 — Built metadata reconciliation

Reconciles actual wheel METADATA, WHEEL and entry-point records and sdist PKG-INFO against the reviewed Git tree. Keeps source and raw/normalised artifact identities, verifies the prerelease tag and Python coverage, and checks runtime members, requirements, extras, licence expressions and tracked licence files, and typing markers. G02 and G07 observations have separate outcomes. [Metadata gates](../src/pkgflight/gates/artifacts.py)

On 1 December 2026, three CPython 3.11.13 integration tests exited 0 with packaging 25.0 and an actual pre-release built by setuptools 80.9.0. Mutated wheel metadata had a recomputed, valid RECORD and still refused changed identity, Python coverage and dependencies. Missing METADATA and a false wheel tag also refused. Reviewed the PyPA core metadata, PEP 621 and compatibility-tag specifications and the Python typing distribution contract. [Metadata tests](../tests/integration/test_metadata.py) · [Core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/) · [Pyproject metadata](https://packaging.python.org/en/latest/specifications/pyproject-toml/) · [Compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/) · [Typing package distribution](https://typing.python.org/en/latest/spec/distributing.html)

## PF-W04-T04 — Independent installed-artifact checks

The wheel and sdist each run in a fresh venv outside the source tree, with separate home and temporary paths and the exact wheelhouse used for the build. The receipt includes the artifact digest, interpreter, pip version, installed distribution, import path relative to venv site-packages, pip check and script smoke outcomes. Extras use separate environments and missing extra dependencies are explicit findings. A complete G10 observation requires successful base and extra installations for each declared Python cell bound to the same artifact digests.

Four macOS integration tests passed on 1 December 2026 using CPython 3.11.13 and pip 25.1.1. The benign fixtures exercise wheel and sdist installs, an import available only on the poisoned host PYTHONPATH, an sdist with a real failing build hook, a missing extra, and incomplete or misbound matrix evidence. Reviewed CPython 3.11 venv and the pip install, alternate interpreter and check documentation. The sdist uses pip build isolation. The per-verification default is 240 seconds with a 1 MiB cap per output stream, and scripts use the declared entry point with `--help`. [Installer](../src/pkgflight/adapters/installer.py) · [Install tests](../tests/integration/test_installed_artifacts.py) · [CPython venv](https://docs.python.org/3.11/library/venv.html) · [pip target interpreter](https://pip.pypa.io/en/stable/topics/python-option/) · [pip check](https://pip.pypa.io/en/stable/cli/pip_check/)

The merge review reproduced a passing outcome after deleting import evidence from an actual wheel receipt. The revised install and matrix reducers require all expected steps, successful exits and output digests. Omitting either the import or CLI step now refuses. All four local install tests passed after the repair.

## PF-W04-T05 — Bounded rebuild comparison

Two fresh builds of one reviewed tree compare raw wheel and sdist digests and report differing members and archive metadata. The experiment binds the interpreter, pip, backend, frontend, zlib, wheelhouse hashes and fixed environment values. Its parity receipt is independent of build and installed-artifact gate outcomes. The deterministic Flit Core fixture uses a fixed epoch. The setuptools control varies one generated file with the scratch path. [Rebuild scope](REPRODUCIBILITY_SCOPE.md) · [Experiment](../src/pkgflight/adapters/rebuild.py) · [Rebuild tests](../tests/integration/test_reproducibility.py)

On 1 December 2026, the full local suite exited 0 with 155 tests on each of CPython 3.11.13, 3.12.3 and 3.13.13. Every local Flit experiment matched both digests. The locally observed wheel SHA-256 was `f3f0c3497a6bc0760d4e5b419f6c01ddbfe3c64b18c1a05b9e1f940749f9e94a` and the sdist SHA-256 was `09e294a475bea5ac921bd1caf2f0395444c5d35546b6d2aef4b9577ad07db153`. The setuptools control named the changed generated member in each distribution.

The pre-merge build-admission review reproduced and fixed an inspection-only report bypass. The pinned Flit fixture matched the same two digests on both hosted runs. A fresh Git-archive replay installed one exact synthetic wheel and sdist on all three CPython versions and produced a passing same-artifact G10 observation. The later merge review repaired missing install-step checks. All five W04 PRs merged in order and the final main revision passed all three jobs. [Earlier hosted run](https://github.com/CheyLoveday/pkgflight/actions/runs/46766359469) · [Merged W04 workflow](https://github.com/CheyLoveday/pkgflight/actions/runs/46770465269)

## PF-W05-T01 — Canonical JSON and offline schemas

The v1 reader rejects duplicate keys, BOMs, non-NFC strings, unpaired surrogates, floats and future schema versions. Canonical encoding sorts keys by Unicode scalar order and preserves array order. Candidate gate and artifact arrays have additional ordering and uniqueness checks. Shipped candidate schema contains exactly 11 pre-seal gates as recorded in ADR 0002. The archived design contracts retain their exact bytes.

Local CPython 3.11.13 passed all 34 focused evidence and config tests. The golden bytes are hand-written and independent of the serializer. The bundled schema registry uses the pinned jsonschema 4.26.0 and referencing 0.37.0 without a retrieval callback. [Evidence tests](../tests/unit/test_evidence_schema.py) · [Canonical JSON](../src/pkgflight/evidence/canonical.py) · [Offline schema references](https://python-jsonschema.readthedocs.io/en/stable/referencing/)

## PF-W05-T02 — Immutable candidate seal

The approved CLI derives the candidate from one build and exact wheel and sdist install evidence. The candidate ID uses the specified domain prefix and canonical subject bytes. Each pre-seal gate has a hash-named receipt, and G11 is recorded outside the subject. The manifest is the last atomic write. Exclusive output admission refuses an existing destination before running commands. Candidate receipts carry a credential-free repository locator and use placeholders for volatile local build paths.

The manifest tests compare the historical example and runtime subject against an independent SHA-256 oracle and refuse changed config bytes, swapped artifacts, missing gates and unexpected files. The real CLI integration test rejects missing approval and validates both output file hashes after a complete offline fixture build and install. Reviewed POSIX dirfd and pip target-environment behavior for CPython 3.11 and the selected local pip. [Candidate tests](../tests/integration/test_candidate.py) · [Manifest oracle](../tests/unit/test_manifest_hashes.py) · [POSIX file operations](https://docs.python.org/3.11/library/os.html) · [pip target interpreter](https://pip.pypa.io/en/stable/topics/python-option/)

## PF-W05-T03 — Standalone verifier and tamper suite

`verify` recomputes the canonical ID, policy, raw artifact bytes and length, archive and metadata observations, gate receipt binding and declared install coverage with no source checkout. It observes G12 independently and returns distinct typed results for missing, negative and invalid evidence. Its directory descriptor pins the candidate root and all child reads refuse links and special files. The optional expected ID enables a separate trust anchor.

Twenty-four targeted macOS CPython 3.11.13 tests passed. The controls cover a swapped distribution, a one-bit mutation, a changed passing gate claim, changed config bytes, an extraneous symlink, a missing receipt and a witnessed negative gate. A clean wheel-installed verifier with only its venv on PATH ran after deleting the synthetic source checkout and observed G12. The same installed command refused changed bytes with exit 5. The source suite also denies subprocess and socket creation during verification. [Tamper tests](../tests/mutations/test_verifier.py) · [Installed smoke](../tests/smoke/installed_artifacts.py) · [Directory-relative operations](https://docs.python.org/3.11/library/os.html#paths-relative-to-directory-descriptors)

## PF-W05-T04 — Append-only lifecycle observations

Receipt filenames bind the candidate and event IDs. Exact retries reuse the existing bytes, and a changed retry refuses. The report verifies the bundle first and replays sequenced observations through the legal transition reducer. The reducer requires separately verified TestPyPI, GitHub and PyPI witnesses before advancing the respective states or claiming publication. It compares observed release artifact hashes with the sealed pair.

Eighteen focused CPython 3.11.13 tests passed, including deterministic replay, a byte-identical retry, a conflicting retry, a foreign candidate, an out-of-order production observation and a forged approval. An additional CLI run built one pair and performed separate real wheel and sdist installs on CPython 3.11.13, 3.12.3 and 3.13.13. Offline verification and the lifecycle report passed, with the standalone candidate reporting `NOT_PUBLISHED`. The provider outcomes in the lifecycle unit tests use explicit synthetic trusted witnesses. [Lifecycle tests](../tests/unit/test_lifecycle.py) · [Receipt storage](../src/pkgflight/evidence/receipts.py)

The final verifier review reproduced a negative gate masking a damaged artifact and added a regression. The corrected verifier rehashes the raw pair before returning a blocking gate result. A fresh Git-archive replay rechecked the exact candidate sealed across all three interpreters. The four implementation draft heads passed on Ubuntu CPython 3.11.13, 3.12.3 and 3.13.13. The full stack ran 179 tests per job, plus offline installed-package smoke tests. [Corrected verifier run](https://github.com/CheyLoveday/pkgflight/actions/runs/46773746919) · [Full implementation run](https://github.com/CheyLoveday/pkgflight/actions/runs/46773807626)

The W05 merge review found that changed payloads could reach the writer after the manifest was prepared. The writer now rechecks candidate ID, artifact lengths and digests, config and policy digests, and every receipt before output. All four PRs merged in order after their hosted checks. [Final W05 main workflow](https://github.com/CheyLoveday/pkgflight/actions/runs/46775651245)

## PF-W06-T01 — Candidate verification and attempt checkpoint

The candidate command claims a fresh output and records source, build, archive, install, seal, verifier and output phases. It verifies a private bundle before publishing the final manifest and G12 witness. The operational journal begins as `INCOMPLETE` and can survive an interrupted run. A later approved source revision uses a different output and candidate ID. The report always obtains qualification from the verifier.

Five focused candidate and tamper tests passed on CPython 3.11.13. A real setuptools build interrupted by SIGTERM and a package modified between install and sealing both retained incomplete checkpoints without publishing a candidate manifest. A second approved Git revision left its previous candidate byte-identical. Reviewed CPython 3.11 signal delivery, POSIX directory ownership and the existing process-group cleanup. [E2E tests](../tests/e2e/test_candidate.py) · [Signal handlers](https://docs.python.org/3.11/library/signal.html#execution-of-python-signal-handlers) · [Directory-relative operations](https://docs.python.org/3.11/library/os.html#paths-relative-to-directory-descriptors)

## PF-W06-T02 — Exact-file staging contract

The staging adapter starts from an independently verified candidate snapshot and binds its raw payloads to the two sealed file records. The caller supplies an isolated TestPyPI transport and candidate-bound staging authority. The repository's adapter manages neither credentials nor a production route. A registry listing can reconcile an upload attempt. G13 requires separate raw download evidence.

A CPython 3.11.13 loopback HTTP test verified both expected files and idempotent reconciliation, and exercised conflict, partial acceptance, missing OIDC authority, bounded 429 retries, an ambiguous 503 after acceptance, and wrong local and remote hashes. Per-operation and overall retry limits are explicit inputs. An acknowledged or ambiguous file is reconciled by subsequent listing before any later stage decision. [Mock service](../tests/integration/test_stage_mock.py) · [TestPyPI guide](https://packaging.python.org/en/latest/guides/using-testpypi/) · [Trusted publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)

## PF-W06-T03 — Independent TestPyPI readback

The read-only adapter requests the exact normalized name and version, validates the Warehouse listing, and downloads each expected file individually. G13 requires agreement between the sealed SHA-256, listed SHA-256, fetched bytes and length for both files. The live transport permits documented TestPyPI hosts, refuses redirects and ambient proxies, and uses bounded JSON and artifact reads. It performs no installation or upload. The stdlib socket timeout bounds individual blocking operations; the adapter checks elapsed time between reads and attempts.

Three CPython 3.11.13 staging and readback tests passed. The loopback Warehouse fixture produced a passing mock G13 and refused a one-file release, a stale version, a wrong index digest and changed downloaded bytes. [Readback test](../tests/e2e/test_stage_readback.py) · [Warehouse JSON API](https://docs.pypi.org/api/json/) · [TestPyPI artifact host](https://packaging.python.org/en/latest/tutorials/packaging-projects/#locally-testing-your-distribution-package) · [urllib transport](https://docs.python.org/3.11/library/urllib.request.html)

On 2026-12-02, a tag-restricted GitHub Actions workflow published the sealed synthetic wheel and sdist for `pkgflight-g13-cheyloveday-20261202==0.1.0` using TestPyPI Trusted Publishing. Live G13 passed. The TestPyPI listing, both independently downloaded files and the G12 candidate agreed on SHA-256 and length. The first run stopped at OIDC because TestPyPI had no matching pending publisher. The retry used the same candidate after the entry was saved and checked. [Live G13 receipt](PF-W06-T03-live-g13.json) · [TestPyPI release](https://test.pypi.org/project/pkgflight-g13-cheyloveday-20261202/0.1.0/) · [Tagged workflow run](https://github.com/CheyLoveday/pkgflight/actions/runs/46818424744) · [First run](https://github.com/CheyLoveday/pkgflight/actions/runs/46817123561)

## PF-W06-T04 — Release handoff and custody proof

The handoff independently verifies the bundle, compares both observed TestPyPI hashes with its sealed artifact descriptors, and checks the bytes retrieved from the pinned custody archive. The packet records source, policy, G00–G13, both file identities, immutable GitHub artifact locator and review deadline. Human decision fields remain empty. The synthetic fixture uses an injected mock archive fetch and a loopback registry. Protected approval and real artifact custody are separate deployment steps.

Three CPython 3.11.13 readback and handoff tests passed. A second reviewer context recreated the exact packet after removing the synthetic source checkout. Missing stage digests, expired retention, missing fetch, corrupt ZIP bytes and a ZIP missing the manifest all held the packet. GitHub's artifact API provides numeric IDs, archive digest and expiry. The packet records the stable endpoint instead of its temporary redirect. [Reviewer procedure](RELEASE_HANDOFF_TEMPLATE.md) · [Handoff tests](../tests/e2e/test_release_handoff.py) · [GitHub artifact API](https://docs.github.com/en/rest/actions/artifacts)

The four W06 implementation heads passed all three hosted Ubuntu jobs. The complete stack passed 187 tests per interpreter, and both installed package smoke paths passed. A fresh Git archive of the implementation separately passed the loopback readback and handoff controls. The default branch carries the development workflow. The isolated staging tag established live G13 for the disposable fixture. W06-T04's handoff tests use mock readback and custody. A live end-to-end handoff remains open. [Full implementation run](https://github.com/CheyLoveday/pkgflight/actions/runs/46777820123)
