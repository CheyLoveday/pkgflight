# Acceptance traceability and independent evidence map

The 16 PF-I invariants from `spec/01_PRODUCT_CONTRACT.md` are mapped to implementation tickets. `gates.csv` separately maps G00–G15 to owner tasks. The checks below are **required future tests**, not executed test results.

| Invariant | Ticket(s) | Discriminating test |
|---|---|---|
| PF-I01 — All gates have typed receipts | PF-W03-T01, PF-W05-T02 | gate removal and missing-evidence mutation |
| PF-I02 — Static operations never execute code | PF-W02-T04 | import side effect sentinel |
| PF-I03 — Dirty/unresolved Git blocks | PF-W03-T02 | dirty Git, moved-tag fixture |
| PF-I04 — Candidate binds source-policy-build-artifact | PF-W05-T02 | cross-subject digest swaps |
| PF-I05 — Built distribution identity agrees | PF-W04-T03 | wheel/sdist/name/tag mismatch |
| PF-I06 — Sealed candidate bytes immutable | PF-W05-T02, PF-W06-T01 | one-byte mutation and rerun new candidate |
| PF-I07 — Skipped/missing required gate refuses | PF-W03-T01, PF-W03-T04 | required-gate removal and timeout |
| PF-I08 — Verifier offline and non-executing | PF-W05-T03 | no-network/offline and side-effect fixture |
| PF-I09 — PR jobs lack publish authority | PF-W07-T01 | untrusted fork PR simulation |
| PF-I10 — Separate index publisher identities | PF-W07-T03, PF-W07-T04 | OIDC repository/environment mismatch |
| PF-I11 — Production requires human approval | PF-W07-T04 | fake-approval mutation |
| PF-I12 — Retries reconcile actual hashes | PF-W06-T02, PF-W06-T03, PF-W07-T05 | partial remote state/409/429 |
| PF-I13 — Templates pinned and versioned | PF-W08-T01, PF-W08-T04 | moved ref and .copier answers integrity |
| PF-I14 — No unreviewed adopt writes | PF-W08-T03, PF-W08-T05 | dirty repo/symlink/unplanned edit |
| PF-I15 — Claimed support has real run receipts | PF-W04-T04, PF-W10-T02 | unexercised Python version cell |
| PF-I16 — Fresh external state not historical inference | PF-W00-T01, PF-W09-T01, PF-W09-T03 | not-found uncertainty and stale registry state |

## Completion rule

No milestone may be reported as fully verified while any PF-I invariant in its scope lacks positive and negative executable evidence, even if source unit tests are green. A test must discriminate against a deliberately broken implementation; do not count a vacuous assertion.

## Evidence boundaries

Internal SHA checks demonstrate file integrity relative to a trusted expected hash, not identity or scientific truth. Publisher identities/attestations and human approval must be independently observed. Adopter-specific scientific tests (ExactCIs methods and eprocesses statistical/streaming behaviour) are external quality controls that PkgFlight cannot replace.
