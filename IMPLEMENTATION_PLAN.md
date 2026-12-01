# PkgFlight implementation plan

Updated 1 December 2026. The target is an installed CLI that can inspect a pure-Python project without executing its code, qualify a wheel and sdist, and seal the exact bytes for offline verification and protected publication. The 4 November 2026 bundle is the proposed design pending W00 reconciliation. Follow the [task dependency graph](docs/design/PkgFlight_Dev_Bundle_20261104/task_index.json), [wave checkpoints](docs/design/PkgFlight_Dev_Bundle_20261104/WAVES.md) and [ticket instructions](docs/design/PkgFlight_Dev_Bundle_20261104/TASK_INDEX.md).

## W00 source authority

At the design intake, `PF-W00-T01` was the first ticket. See the [development receipts](registers/DEVELOPMENT_STATUS.md) for the approved local target, implementation progress and next checkpoint. The inventory checks below describe the dated intake.

| Ticket | Planned outputs in the selected implementation repository | Acceptance and dependency |
| --- | --- | --- |
| [PF-W00-T01](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T01.md) | `registers/BASELINE_SOURCE.md` and `registers/SOURCE_INVENTORY.json`. If source is recovered, record owner, remote, default branch, exact SHA, worktree, tags, product interfaces, tests and workflows, and capture an independent file manifest. Record visible registry versions and filenames. | Independent reads corroborate source identity or document their access limits. Unseen repository and release history stay unknown. |
| [PF-W00-T02](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T02.md) | `registers/RECONCILIATION.md` and `registers/ADR-0001.md`. Compare the recovered source and original specification with the bundle. Track existing behaviour, compatibility decisions and unavailable evidence. | Starts after T01. Each discovered interface maps to a requirement or open decision. If the original specification is unavailable, record the gap explicitly. |
| [PF-W00-T03](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T03.md) | `registers/CONTRACT_FREEZE.md` and `registers/ADR-0002.md`. Freeze the approved repository and branch, command grammar, schemas, gate ownership and minima, interpreter baseline, release version source, protected environments and W01 write scope. | Starts after T02. The maintainer approves the contract and source target. Config-driven publication is rejected. Only then can W01 start. |

If no previous source is recoverable, T03 needs the maintainer’s decision on where to start a new repository. The local intake folder is a possible location. If source is recovered, use that repository and preserve its compatible interfaces.

### Design decisions to reconcile

- G03 ownership is ambiguous. The gate registry assigns it to `PF-W02-T04`, which connects static inventory facts to `inspect` and `doctor`. The `PF-W03-T02` ticket also names G03 and requires passing gate evidence. A proposed split is W02 producing static facts and W03 issuing the qualification receipt. Record the agreed owner and acceptance boundary before implementation. [Gate registry](docs/design/PkgFlight_Dev_Bundle_20261104/gates.csv) · [W02 ticket](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W02_static_inspection_and_configuration/PF-W02-T04.md) · [W03 ticket](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W03_deterministic_gates_and_reporting/PF-W03-T02.md)
- The CLI table lists `init --dry-run` while the write rule requires `--apply`. Freeze the exact syntax and reviewed plan-digest requirement together with `adopt` and `sync`. [CLI and config](docs/design/PkgFlight_Dev_Bundle_20261104/spec/03_CLI_AND_CONFIG.md)

## Wave checkpoints

| Wave | Tasks | Observable exit |
| --- | ---: | --- |
| [W00](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/README.md) · Source recovery | 3 | **M0.** Source and registry findings recorded, contract reconciled, development target chosen. |
| [W01](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W01_core_foundation_and_interfaces/README.md) · Foundation | 4 | Wheel and sdist install cleanly. Both CLI entry points agree on version. Domain types, exit codes and test fixtures are in place. |
| [W02](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W02_static_inspection_and_configuration/README.md) · Static inspection | 4 | Installed `inspect` and `doctor` report Git, metadata and config facts. The side-effect sentinel stays untouched. Invalid config or unsafe paths are refused. |
| [W03](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W03_deterministic_gates_and_reporting/README.md) · Source gates | 5 | **M1.** Deterministic source reports record evidence and refuse missing, skipped or failed required gates. |
| [W04](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W04_build_and_installed_artifacts/README.md) · Build and install | 5 | Record one candidate build. Inspect both distributions and install each in its own clean environment outside the source checkout. Reject metadata or version mismatches. |
| [W05](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W05_sealed_evidence_and_independent_verifier/README.md) · Seal and verify | 4 | **M2.** A separate offline environment verifies the candidate. Changed bytes, swapped bindings and missing evidence fail verification. |
| [W06](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W06_candidate_lifecycle_and_staging/README.md) · Staging | 4 | Candidate transitions and registry reconciliation pass controlled tests. The live staging gate requires authorised TestPyPI readback with matching downloaded digests. |
| [W07](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W07_protected_ci_publication_authority/README.md) · Protected CI | 5 | **M3.** Source CI lacks publishing credentials. Protected jobs consume sealed bytes and require the approved human and registry checks. Workflow qualification needs real platform evidence in an authorised disposable setup. |
| [W08](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W08_templates_and_safe_adoption/README.md) · Templates | 5 | Pinned Copier templates produce an installable fixture. Preview is the default, and apply checks the reviewed diff and destination. |
| [W09](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W09_two_adopter_pilots_and_sign_off/README.md) · Pilots | 5 | **M4.** Qualify `eprocesses` before ExactCIs. Bind each pilot’s installed-artifact and independent scientific checks to its own baseline and candidate. |
| [W10](docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W10_self_host_harden_and_release_decision/README.md) · Self-qualification | 3 | **M5.** PkgFlight qualifies its own artifact, records exercised support, completes independent security review and receives a GO/HOLD decision. |

Keep the bundle’s wave order for acceptance. Its named opportunities for overlapping work are W02-T01/T02/T03 after W01-T02, W04-T02/T03 after W04-T01, early W07-T01 after W03-T05, and W08-T01 prototyping after W02-T03. Use those openings only when inputs are stable and writes are disjoint. Read-only adopter discovery can overlap where the wave permits it. Keep ExactCIs qualification behind the accepted `eprocesses` pilot.

## Working through tickets with odskills

1. Use the experimental plugin’s `plan-development-work` to scope one ticket and bind it to predecessor receipts and the exact starting source. Record the owned paths, observable behaviour and stop condition. Use one bounded PR per ticket once the repository is selected. [Bundle handoff](docs/design/PkgFlight_Dev_Bundle_20261104/agents/IMPLEMENTATION_HANDOFF.md)
2. Use `functional-core-design` where a task establishes a boundary between pure policy, evidence or lifecycle logic and Git, filesystem, subprocess or registry effects. Use `select-code-tests` where test selection needs judgment. The bundle’s positive and adverse controls govern each ticket. [Architecture](docs/design/PkgFlight_Dev_Bundle_20261104/spec/02_ARCHITECTURE.md) · [Assurance plan and target commands](docs/design/PkgFlight_Dev_Bundle_20261104/spec/07_TEST_AND_ASSURANCE.md)
3. Before implementing platform-specific work, read current official docs and check the selected versions or action SHAs. In the ticket record source links, date, permissions, version-specific limits and relevant failure behaviour. Verify real behaviour at the scope authorised for the platform. Examples include Python build/install isolation in W04, GitHub Actions and registry permissions, readback and retry in W06–W07, and Copier trust, update and conflict behaviour in W08. [Design provenance and source links](docs/design/PkgFlight_Dev_Bundle_20261104/registers/DECISIONS_AND_PROVENANCE.md)
4. Verify the normal caller path and the ticket’s negative controls. Use `review-code-change` on the actual diff before closure. Record exact source SHA, commands, exit codes, environments, evidence locations and independent review in the receipt. Keep mutable task status in the implementation repository. [Invariant traceability](docs/design/PkgFlight_Dev_Bundle_20261104/ACCEPTANCE_TRACEABILITY.md) · [Release sign-off](docs/design/PkgFlight_Dev_Bundle_20261104/registers/RELEASE_SIGNOFF.md)

Live uploads, publishing credentials, protected environment changes and adopter migrations depend on their own approval. A GO decision and a registry-confirmed publication are separate records.

## Intake checks on 1 December 2026

### Bundle integrity

- `unzip -tq PkgFlight_Dev_Bundle_20261104.zip` passed. ZIP SHA-256 is `124d7613fdf9ab35a2d554c2fb22a2c7a65ea62093bb8d615afd098a8153bf1b`.
- The bundled validator passed under Python 3.12.3 with `jsonschema` 4.20.0 and `referencing` 0.36.2. It checked 11 waves, 47 tickets, 16 gates, four schemas with full JSON Schema validation, 113 local links and 91 manifest hashes. The extraction also contains the manifest itself, for 92 files total.
- A separate check compared all 47 ticket IDs and predecessor lists across the JSON graph, CSV execution matrix, Markdown index and individual tickets. All matched. The 16 invariant IDs agree across the traceability tables and product spec. `PF-W00-T01` is the only task without a predecessor.

### Source and registry discovery

- `git status --short --branch` reported that this folder is outside a Git repository. A filename search in `/Users/chey/Coding_Projects` found no matching source or original specification beyond the supplied bundle material. The filesystem denied enumeration of `Documents` and `Downloads` in this session.
- The GitHub connector found no repository matches under `CheyLoveday` for the project or its earlier names. The direct repository metadata calls and connector README lookup for the intended name returned HTTP 404. Private or renamed source, branch and SHA remain unknown. [PkgFlight metadata](https://api.github.com/repos/CheyLoveday/pkgflight) · [Overdog Package Factory metadata](https://api.github.com/repos/CheyLoveday/overdog-package-factory) · [PkgFactory metadata](https://api.github.com/repos/CheyLoveday/pkgfactory)
- Both public JSON endpoints returned HTTP 404 for `pkgflight`. No release versions or filenames were observed. Historical publication status remains unknown. [PyPI project JSON](https://pypi.org/pypi/pkgflight/json) · [TestPyPI project JSON](https://test.pypi.org/pypi/pkgflight/json)

The intake checks concern the archive and visible source identifiers. Product implementation, installed-package tests, platform qualification, adopter pilots and release sign-off remain pending.
