# PF-W00-T02 — Reconciliation

The local intake baseline is commit `abf44ae42395828f6779c9b3af65b11950d4fe5c` on `main`. The maintainer asked to proceed after reviewing the W00 source recovery status, so this workspace is the development target for the recovered design. [Baseline and search limits](BASELINE_SOURCE.md) · [Source inventory](SOURCE_INVENTORY.json)

The original `pkgflight_canonical_specification.md` is **unavailable**. Existing product source, installed interfaces and release history remain unknown outside the searched locations. The intake commit contains the design archive and research records. The consolidated v1 requirements supply the starting contract for new local code. [Provenance](../docs/design/PkgFlight_Dev_Bundle_20261104/registers/DECISIONS_AND_PROVENANCE.md) · [ADR 0001](ADR-0001.md)

| Area | Disposition | Requirement or decision |
| --- | --- | --- |
| Package, import, CLI and config names | Keep historical intent | Use `pkgflight` and `pkgflight.toml`. [Product contract](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/01_PRODUCT_CONTRACT.md) |
| Exact command grammar and exit codes | Adopt the proposed v1 contract | Preserve documented commands and exits. Resolve template apply syntax in T03. [CLI and config](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/03_CLI_AND_CONFIG.md) |
| Gate IDs, schema formats and candidate receipts | Adopt the proposed v1 contract | Preserve G00–G15 and the four versioned schemas. Resolve G03 ownership in T03. [Policy](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/05_GATES_AND_POLICY.md) · [Evidence](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/04_EVIDENCE_AND_SCHEMAS.md) |
| Historical template lineage | Unknown | Keep the Copier design. W08 must establish an exact template revision, demonstrate the reviewed diff and refuse stale or unsafe apply. [Adoption](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/08_ADOPTION_AND_OPERATIONS.md) |
| Existing release infrastructure, credentials and published versions | Unknown | W06–W07 require fresh protected-environment and digest receipts at the relevant revision. Configuration cannot grant publication authority. [Security and release](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/06_SECURITY_AND_RELEASE.md) |
| Adopter source and scientific baselines | Unknown for qualification | Recheck each pilot's own source, public artifacts and scientific controls in W09. Qualify `eprocesses` first. [Pilot requirements](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/08_ADOPTION_AND_OPERATIONS.md) |

The first required product evidence is a clean wheel and sdist install under W01. Static non-execution, gate refusal, build and evidence integrity checks follow in W02–W05. Platform permission, approval and registry claims require the independent observations in W06–W07. [Assurance requirements](../docs/design/PkgFlight_Dev_Bundle_20261104/spec/07_TEST_AND_ASSURANCE.md)
