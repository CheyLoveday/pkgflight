# Task index — dependency-ordered small PRs

**Status:** all tickets are requirements, not claims of implementation.  
**Execution:** one ticket per PR; finish all blocking tasks of a wave before declaring its milestone closed.  

| ID | Ticket | Depends on | Target |
|---|---|---|---|
| **W00** | **Recovery and authority freeze** | — | **M0** |
| PF-W00-T01 | [Locate and freeze actual PkgFlight authority](tasks/W00_recovery_and_authority_freeze/PF-W00-T01.md) | — | M0 |
| PF-W00-T02 | [Reconcile original specification against baseline](tasks/W00_recovery_and_authority_freeze/PF-W00-T02.md) | PF-W00-T01 | M0 |
| PF-W00-T03 | [Freeze release authority, scopes and implementation contract](tasks/W00_recovery_and_authority_freeze/PF-W00-T03.md) | PF-W00-T02 | M0 |
| **W01** | **Core foundation and interfaces** | — | **M1** |
| PF-W01-T01 | [Build minimal installable product skeleton](tasks/W01_core_foundation_and_interfaces/PF-W01-T01.md) | PF-W00-T03 | M1 |
| PF-W01-T02 | [Implement immutable domain types and errors](tasks/W01_core_foundation_and_interfaces/PF-W01-T02.md) | PF-W01-T01 | M1 |
| PF-W01-T03 | [Implement thin CLI router and stable exit codes](tasks/W01_core_foundation_and_interfaces/PF-W01-T03.md) | PF-W01-T02 | M1 |
| PF-W01-T04 | [Establish CI, fixtures and independent goldens](tasks/W01_core_foundation_and_interfaces/PF-W01-T04.md) | PF-W01-T03 | M1 |
| **W02** | **Static inspection and configuration** | — | **M1** |
| PF-W02-T01 | [Safe pyproject and Git source inventory](tasks/W02_static_inspection_and_configuration/PF-W02-T01.md) | PF-W01-T02 | M1 |
| PF-W02-T02 | [Secure path and archive-path normalization](tasks/W02_static_inspection_and_configuration/PF-W02-T02.md) | PF-W01-T02 | M1 |
| PF-W02-T03 | [Closed TOML policy parser and default minima](tasks/W02_static_inspection_and_configuration/PF-W02-T03.md) | PF-W01-T02 | M1 |
| PF-W02-T04 | [Static inspect and doctor reports](tasks/W02_static_inspection_and_configuration/PF-W02-T04.md) | PF-W02-T01, PF-W02-T02, PF-W02-T03, PF-W01-T03 | M1 |
| **W03** | **Deterministic gates and reporting** | — | **M1** |
| PF-W03-T01 | [Deterministic gate registry and reducer](tasks/W03_deterministic_gates_and_reporting/PF-W03-T01.md) | PF-W02-T03, PF-W01-T02 | M1 |
| PF-W03-T02 | [Source gates G01–G03 and version/tag consistency](tasks/W03_deterministic_gates_and_reporting/PF-W03-T02.md) | PF-W03-T01, PF-W02-T01 | M1 |
| PF-W03-T03 | [Approved subprocess runner for G04](tasks/W03_deterministic_gates_and_reporting/PF-W03-T03.md) | PF-W03-T01, PF-W01-T03 | M1 |
| PF-W03-T04 | [Policy profiles and gate command dependencies](tasks/W03_deterministic_gates_and_reporting/PF-W03-T04.md) | PF-W03-T01, PF-W03-T03 | M1 |
| PF-W03-T05 | [Stable machine-readable run report](tasks/W03_deterministic_gates_and_reporting/PF-W03-T05.md) | PF-W03-T01, PF-W02-T04 | M1 |
| **W04** | **Build and installed artifacts** | — | **M2** |
| PF-W04-T01 | [Isolated one-time sdist/wheel build](tasks/W04_build_and_installed_artifacts/PF-W04-T01.md) | PF-W03-T02, PF-W03-T03, PF-W03-T04 | M2 |
| PF-W04-T02 | [Archive and path safety verifier G07](tasks/W04_build_and_installed_artifacts/PF-W04-T02.md) | PF-W04-T01, PF-W02-T02 | M2 |
| PF-W04-T03 | [Distribution metadata and version reconciliation](tasks/W04_build_and_installed_artifacts/PF-W04-T03.md) | PF-W04-T01, PF-W03-T02 | M2 |
| PF-W04-T04 | [Clean wheel and sdist installation gates](tasks/W04_build_and_installed_artifacts/PF-W04-T04.md) | PF-W04-T02, PF-W04-T03 | M2 |
| PF-W04-T05 | [Rebuild comparison and environment qualification](tasks/W04_build_and_installed_artifacts/PF-W04-T05.md) | PF-W04-T04 | M2 |
| **W05** | **Sealed evidence and independent verifier** | — | **M2** |
| PF-W05-T01 | [Strict canonical JSON and schema reader](tasks/W05_sealed_evidence_and_independent_verifier/PF-W05-T01.md) | PF-W03-T05, PF-W04-T04 | M2 |
| PF-W05-T02 | [Sealed candidate manifest and SHA binding](tasks/W05_sealed_evidence_and_independent_verifier/PF-W05-T02.md) | PF-W05-T01 | M2 |
| PF-W05-T03 | [Independent offline verifier with tamper suite](tasks/W05_sealed_evidence_and_independent_verifier/PF-W05-T03.md) | PF-W05-T02 | M2 |
| PF-W05-T04 | [Append-only receipts and lifecycle evidence reducer](tasks/W05_sealed_evidence_and_independent_verifier/PF-W05-T04.md) | PF-W05-T03 | M2 |
| **W06** | **Candidate lifecycle and staging** | — | **M3** |
| PF-W06-T01 | [Candidate command and immutable lifecycle checkpoint](tasks/W06_candidate_lifecycle_and_staging/PF-W06-T01.md) | PF-W05-T04 | M3 |
| PF-W06-T02 | [TestPyPI publisher adapter contract and mock](tasks/W06_candidate_lifecycle_and_staging/PF-W06-T02.md) | PF-W06-T01 | M3 |
| PF-W06-T03 | [Staged registry readback and exact digest verification](tasks/W06_candidate_lifecycle_and_staging/PF-W06-T03.md) | PF-W06-T02 | M3 |
| PF-W06-T04 | [Sealed candidate handoff and approval request](tasks/W06_candidate_lifecycle_and_staging/PF-W06-T04.md) | PF-W06-T03 | M3 |
| **W07** | **Protected CI publication authority** | — | **M3** |
| PF-W07-T01 | [PR/source CI with least-privilege permissions](tasks/W07_protected_ci_publication_authority/PF-W07-T01.md) | PF-W03-T05 | M3 |
| PF-W07-T02 | [Release candidate build workflow and immutable storage](tasks/W07_protected_ci_publication_authority/PF-W07-T02.md) | PF-W07-T01, PF-W04-T04, PF-W05-T03 | M3 |
| PF-W07-T03 | [Separate TestPyPI OIDC workflow](tasks/W07_protected_ci_publication_authority/PF-W07-T03.md) | PF-W07-T02, PF-W06-T02 | M3 |
| PF-W07-T04 | [Protected PyPI production promotion workflow](tasks/W07_protected_ci_publication_authority/PF-W07-T04.md) | PF-W07-T03, PF-W06-T04 | M3 |
| PF-W07-T05 | [PyPI readback reconciliation and publication receipts](tasks/W07_protected_ci_publication_authority/PF-W07-T05.md) | PF-W07-T04 | M3 |
| **W08** | **Templates and safe adoption** | — | **M4** |
| PF-W08-T01 | [Version-pinned Copier template baseline](tasks/W08_templates_and_safe_adoption/PF-W08-T01.md) | PF-W02-T03 | M4 |
| PF-W08-T02 | [Safe `init` diff/plan with explicit apply](tasks/W08_templates_and_safe_adoption/PF-W08-T02.md) | PF-W08-T01 | M4 |
| PF-W08-T03 | [Non-destructive existing-repo adoption planner](tasks/W08_templates_and_safe_adoption/PF-W08-T03.md) | PF-W08-T02, PF-W02-T04 | M4 |
| PF-W08-T04 | [Template sync and drift reporting](tasks/W08_templates_and_safe_adoption/PF-W08-T04.md) | PF-W08-T03 | M4 |
| PF-W08-T05 | [Template and adoption mutation assurance](tasks/W08_templates_and_safe_adoption/PF-W08-T05.md) | PF-W08-T04 | M4 |
| **W09** | **Two adopter pilots and sign-off** | — | **M4** |
| PF-W09-T01 | [Discover `eprocesses` baseline and change budget](tasks/W09_two_adopter_pilots_and_sign_off/PF-W09-T01.md) | PF-W05-T03, PF-W08-T03 | M4 |
| PF-W09-T02 | [Qualify first `eprocesses` candidate](tasks/W09_two_adopter_pilots_and_sign_off/PF-W09-T02.md) | PF-W09-T01, PF-W07-T05 | M4 |
| PF-W09-T03 | [Discover ExactCIs current release/export baseline](tasks/W09_two_adopter_pilots_and_sign_off/PF-W09-T03.md) | PF-W09-T02 | M4 |
| PF-W09-T04 | [Qualify ExactCIs artifact without changing statistics](tasks/W09_two_adopter_pilots_and_sign_off/PF-W09-T04.md) | PF-W09-T03 | M4 |
| PF-W09-T05 | [Independent cross-pilot review and acceptance](tasks/W09_two_adopter_pilots_and_sign_off/PF-W09-T05.md) | PF-W09-T04, PF-W08-T05 | M4 |
| **W10** | **Self-host, harden and release decision** | — | **M5** |
| PF-W10-T01 | [PkgFlight self-hosted qualification](tasks/W10_self_host_harden_and_release_decision/PF-W10-T01.md) | PF-W09-T05 | M5 |
| PF-W10-T02 | [Documentation, support matrix and operational freeze](tasks/W10_self_host_harden_and_release_decision/PF-W10-T02.md) | PF-W10-T01 | M5 |
| PF-W10-T03 | [Threat-model retest and protected v1 release decision](tasks/W10_self_host_harden_and_release_decision/PF-W10-T03.md) | PF-W10-T02 | M5 |
