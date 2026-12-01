# PF-W00-T01 — Baseline Source and Registry Inventory

**Ticket:** [`PF-W00-T01`](../docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T01.md) (Wave `W00`, Milestone `M0`)  
**Reconnaissance timestamp:** `2026-12-01T16:54Z–17:03Z` (UTC)  
**Source authority status:** **`UNRESOLVED / UNKNOWN`** — no prior PkgFlight source repository was recovered across accessible local development directories or 101 accessible GitHub repositories.  
**Write / publish actions taken:** None outside `registers/` (`git commit`, `git remote`, source edits, and registry writes were **not** performed).  
**Structured manifest & command log:** [`SOURCE_INVENTORY.json`](SOURCE_INVENTORY.json)

---

## 1. Local Workspace Intake State

| Field | Observed value |
| --- | --- |
| Workspace root | `/Users/chey/Coding_Projects/PkgFlight` |
| Git state | `.git/` initialized; current branch `main` is **unborn** (`0` commits, `0` remotes, `0` tags; `git log` exited `128`) |
| Product source (`src/`, `pyproject.toml`, `tests/`, `.github/workflows/`) | None present |
| Intake files present | [`README.md`](../README.md), [`IMPLEMENTATION_PLAN.md`](../IMPLEMENTATION_PLAN.md), [`IMPLEMENTATION_HANDOVER.md`](../IMPLEMENTATION_HANDOVER.md), [`PkgFlight_Dev_Bundle_20261104.zip`](../PkgFlight_Dev_Bundle_20261104.zip) (SHA-256 `124d7613fdf9ab35a2d554c2fb22a2c7a65ea62093bb8d615afd098a8153bf1b`), and 92 extracted bundle files under `docs/design/PkgFlight_Dev_Bundle_20261104/` |
| Independent file manifest | **96** files totaling **589,389** bytes (excluding `.git/` and `registers/`), recorded with SHA-256 digests in [`SOURCE_INVENTORY.json`](SOURCE_INVENTORY.json) |
| Design bundle validator | `python3 docs/design/PkgFlight_Dev_Bundle_20261104/tools/validate_bundle.py` exited `0`: `OK: 11 waves, 47 tasks, 16 gates, 4 schema files, 113 local links, 91 hashed files` (`JSON schema validation: complete`) |
| Toolchain observed | Python `3.12.3`, Git `2.47.1`, `curl 8.7.1`, `jq-1.7.1-apple`, `gh` CLI (authenticated via keyring as `CheyLoveday`) |
| `odskills` applied | `odskills` `0.1.0-experimental.hc3681b0472f8`: `plan-development-work` (task scoping & checkpoint), `review-code-change` (separate read-only second-pass review) |

---

## 2. Two-Method Discovery and Corroboration

### 2.1 Local Filesystem

| Check | Command | Exit | Scope & access limits | Observed outcome | Classification |
| --- | --- | ---: | --- | --- | --- |
| Shallow project search | `find /Users/chey/Coding_Projects -maxdepth 2 -iname "*pkg*" -o -iname "*flight*" -o -iname "*overdog*" -o -iname "*eprocess*" -o -iname "*exactci*"` | `0` | `/Users/chey/Coding_Projects` (`maxdepth 2`, `BypassSandbox=true`) | Matched `/Users/chey/Coding_Projects/PkgFlight` (plus its ZIP), adopter/related paths (`Archive/ExactCIs*`, `copilot-worktrees/ExactCIs`, `formal_maths/eprocess-notes`), and `Overdog*` repos; no prior PkgFlight checkout | `observed` |
| Deep artifact search | `find /Users/chey/Coding_Projects -maxdepth 4 -iname "*pkgflight*" -o -iname "*pkgfactory*" -o -iname "*package-factory*" -o -iname "*canonical_spec*"` | `0` | `/Users/chey/Coding_Projects` (`maxdepth 4`, `BypassSandbox=true`) | Matched only `/Users/chey/Coding_Projects/PkgFlight`, `PkgFlight_Dev_Bundle_20261104.zip`, and `docs/design/PkgFlight_Dev_Bundle_20261104`; no `pkgflight_canonical_specification.md` or source code | `observed` |
| User folders check | `find /Users/chey/Documents /Users/chey/Downloads -maxdepth 3 ...` | `1` | macOS TCC denied read access (`Operation not permitted`) even with `BypassSandbox=true` | Contents of `~/Documents` and `~/Downloads` are unreadable from this session | **`unknown`** |

### 2.2 Authenticated GitHub Account (`CheyLoveday`)

Authenticated as `CheyLoveday` (`gh auth status`, exit `0`; token scopes: `gist`, `read:org`, `repo`, `workflow`).

| Method | Command | Exit | Scope & limits | Observed outcome |
| --- | --- | ---: | --- | --- |
| Read 1 (GraphQL) | `gh repo list --limit 200 --json ...` & `gh org list` & `gh repo list overdog-ai-ltd --limit 200 --json ...` | `0` | Owned user repos (`97` returned) + 1 org (`overdog-ai-ltd`, `3` private repos: `E364_RESULTS_LEDGER`, `sprout`, `ASA`) | `0` repositories matching `pkgflight`, `pkgfactory`, or `overdog-package-factory` |
| Read 2 (REST + Search) | `gh api "user/repos?per_page=100&affiliation=owner,collaborator,organization_member" --paginate --jq '.[].full_name'` | `0` | All `101` accessible repos (`97` `CheyLoveday/*`, `3` `overdog-ai-ltd/*`, `1` `iwade01/LOH_test`) | Corroborates Read 1: `0` matching repositories |
| Search cross-check | `gh search repos pkgflight`, `gh search code pkgflight --owner CheyLoveday`, `gh search code pkgflight_canonical_specification --owner CheyLoveday` | `0` | Public GitHub repo search + code search scoped to `CheyLoveday` | `0` matching repos; `0` hits for `pkgflight_canonical_specification`; `71` code hits for `pkgflight`, **all 71** inside private repo `CheyLoveday/cv-application-pipeline` (CV text claiming `pkgflight` publication, alongside an `evidence-report.md` note that `pkgflight` publication was not independently audited) |

**Scope limit:** Absence across the 101 accessible GitHub repositories does not prove nonexistence under other GitHub accounts, other Git hosts (e.g., GitLab), or deleted/renamed repositories. Those remain **`unknown`**.

### 2.3 Public Package Indexes (PyPI & TestPyPI)

| Target | Read 1 (Warehouse JSON API) | Read 2 (PEP 691 Simple API) | Observed versions / files | Historical status |
| --- | --- | --- | --- | --- |
| `pkgflight` on PyPI | `GET https://pypi.org/pypi/pkgflight/json` → `HTTP/2 404` (`{"message": "Not Found"}`) | `GET https://pypi.org/simple/pkgflight/` (`Accept: application/vnd.pypi.simple.v1+json`) → `HTTP/2 404` | None visible | **`unknown`** |
| `pkgflight` on TestPyPI | `GET https://test.pypi.org/pypi/pkgflight/json` → `HTTP/2 404` (`{"message": "Not Found"}`) | `GET https://test.pypi.org/simple/pkgflight/` (`Accept: application/vnd.pypi.simple.v1+json`) → `HTTP/2 404` | None visible | **`unknown`** |
| `pkgfactory` on PyPI | `GET https://pypi.org/pypi/pkgfactory/json` → `HTTP/2 404` | Not queried separately | None visible | **`unknown`** |
| `overdog-package-factory` on PyPI | `GET https://pypi.org/pypi/overdog-package-factory/json` → `HTTP/2 404` | Not queried separately | None visible | **`unknown`** |

**Supplementary adopter registry & repo observations (W09 context):**
- **`exactcis` (PyPI):** `GET https://pypi.org/pypi/exactcis/json` → `HTTP/2 200`. Normalized name `exactcis`, latest version `1.1.2`, observed releases: `0.1.0`, `1.0.0`, `1.0.0rc1`, `1.0.0rc2`, `1.1.0`, `1.1.2`. Observed `1.1.2` files:
  - `exactcis-1.1.2-py3-none-any.whl` (`bdist_wheel`, SHA-256 `4520e6362e54c6df73d25f4fc2e16bb01e350202ebc83a3a11c98f65d716c918`)
  - `exactcis-1.1.2.tar.gz` (`sdist`, SHA-256 `2aae40107aa411db970021355850c6d03f603020af0e9378fa87233f11f361ac`)
  - Accessible GitHub repositories observed: `CheyLoveday/ExactCIs` (private), `CheyLoveday/ExactCIs-public` (public).
- **`eprocesses` (PyPI):** `GET https://pypi.org/pypi/eprocesses/json` → `HTTP/2 404`; historical/private index status is **`unknown`**. No `eprocesses` repository was observed in the 101 accessible GitHub repos (local notes exist at `/Users/chey/Coding_Projects/formal_maths/eprocess-notes`).

---

## 3. Epistemic Classification (Observed vs. Historically Stated vs. Unknown)

| Category | Claims |
| --- | --- |
| **Observed** | 1. `/Users/chey/Coding_Projects/PkgFlight` has an unborn `main` branch (`0` commits, `0` remotes, `0` tags), `96` workspace files (`589,389` bytes), no product source/tests/CI, and a passing design bundle validator (`validate_bundle.py`, exit `0`).<br>2. No repository matching `pkgflight`, `pkgfactory`, or `overdog-package-factory` exists under `/Users/chey/Coding_Projects` or the `101` GitHub repositories accessible to `CheyLoveday`.<br>3. `pkgflight` returns `HTTP/2 404` on both JSON and PEP 691 Simple endpoints at public PyPI and TestPyPI as of `2026-12-01T16:57Z`.<br>4. `exactcis` `1.1.2` is live on PyPI (`exactcis-1.1.2-py3-none-any.whl`, `exactcis-1.1.2.tar.gz`). |
| **Historically stated** | 1. Historical agreements `H01–H08` in [`DECISIONS_AND_PROVENANCE.md`](../docs/design/PkgFlight_Dev_Bundle_20261104/registers/DECISIONS_AND_PROVENANCE.md) (24 September 2026 project naming, `pkgflight.toml`, `pkgflight_canonical_specification.md`, Copier workflow, adopters `eprocesses` and `ExactCIs`).<br>2. CV text in `CheyLoveday/cv-application-pipeline` describing `pkgflight` as published (flagged inside that repo's `evidence-report.md` as not independently audited). |
| **Unknown** | 1. Whether prior PkgFlight source or `pkgflight_canonical_specification.md` exists in `~/Documents`, `~/Downloads` (blocked by macOS TCC), another GitHub account/org, another Git host, or offline archives.<br>2. Whether `pkgflight`, `pkgfactory`, `overdog-package-factory`, or `eprocesses` were ever previously published and deleted/yanked on PyPI/TestPyPI or published to a private index (404 never establishes empty history).<br>3. Whether any repository was deleted or renamed before `2026-12-01`. |

---

## 4. Verification and Review Status

- **Deterministic manifest & negative-control verification:** Passed (`python3` check over `96` manifest files / `589,389` bytes, `11` local Markdown links, and mandatory `unknown` negative controls; exit `0`).
- **Design bundle integrity check:** Passed (`python3 docs/design/PkgFlight_Dev_Bundle_20261104/tools/validate_bundle.py`; exit `0`).
- **Clean git refs & working-tree check:** `git branch -a && git tag -l && git remote -v` exited `0` (all empty); `git status -sb` exited `0` showing only untracked intake files plus `registers/`.
- **Second-pass review:** Conducted via a **separate-context read-only agent review** (`research` subagent `857c7da7-feee-4e12-b828-314c2e4a7809` applying `odskills@0.1.0-experimental.hc3681b0472f8:review-code-change`; **not** a human maintainer sign-off). No factual inventory defects were found; review raised process/receipt fixes (now applied) and noted `PF-W00-T01` remains `BLOCKED` on `BLK-W00-01`, `BLK-W00-02`, and `BLK-W00-03`.
- **Coverage limits of second-pass review:** The read-only review agent ran in a sandbox without network access (`curl` to PyPI exited `6`) and without parent-directory traversal (`Operation not permitted`), so live PyPI/GitHub responses and `~/Coding_Projects` traversal rely on the primary reconnaissance commands recorded in [`SOURCE_INVENTORY.json`](SOURCE_INVENTORY.json).

---

## 5. PR Handover Receipt (`PF-W00-T01`)

Skills applied: `odskills@0.1.0-experimental.hc3681b0472f8:plan-development-work`, `odskills@0.1.0-experimental.hc3681b0472f8:review-code-change`.

```yaml
task_id: PF-W00-T01
source_repo: UNRESOLVED
branch: "main (unborn, 0 commits)"
commit_sha: UNRESOLVED
changed_paths:
  - registers/BASELINE_SOURCE.md
  - registers/SOURCE_INVENTORY.json
tests:
  - command: "python3 docs/design/PkgFlight_Dev_Bundle_20261104/tools/validate_bundle.py"
    exit_code: 0
    environment: "Python 3.12.3 (local sandbox)"
    evidence_path: "registers/SOURCE_INVENTORY.json"
  - command: "python3 -c '...verify manifest (96 files, 589389 bytes), negative controls, BASELINE_SOURCE.md links...'"
    exit_code: 0
    environment: "Python 3.12.3 (local sandbox)"
    evidence_path: "registers/SOURCE_INVENTORY.json"
  - command: "git branch -a && git tag -l && git remote -v && echo BRANCH_TAG_REMOTE_OK"
    exit_code: 0
    environment: "git version 2.47.1 (local sandbox)"
    evidence_path: "registers/BASELINE_SOURCE.md"
  - command: "gh repo list / gh api user/repos / gh search repos pkgflight / curl PyPI & TestPyPI JSON & Simple API"
    exit_code: 0
    environment: "gh CLI (CheyLoveday) + curl 8.7.1 (BypassSandbox=true)"
    evidence_path: "registers/SOURCE_INVENTORY.json"
negative_tests:
  - command: "curl -sS -i https://pypi.org/pypi/pkgflight/json & PEP 691 Simple API + TestPyPI + find ~/Documents ~/Downloads"
    exit_code: 0
    environment: "curl 8.7.1 + local TCC-scoped filesystem"
    evidence_path: "registers/SOURCE_INVENTORY.json"
    result: "PASS — HTTP 404 on PyPI/TestPyPI and macOS TCC Operation not permitted (find exit 1) recorded as historical_status=unknown / classification=unknown, not an invented empty history."
reviewer: "separate-context agent review (857c7da7-feee-4e12-b828-314c2e4a7809, odskills review-code-change); human maintainer sign-off pending"
review_decision: BLOCKED
known_blockers:
  - "BLK-W00-01: No prior PkgFlight source repository recovered across Coding_Projects or 101 accessible GitHub repos; maintainer must confirm recovery location or approve bootstrapping a clean repository."
  - "BLK-W00-02: macOS TCC denied read access to ~/Documents and ~/Downloads (Operation not permitted); presence of pkgflight_canonical_specification.md or archived source there is unknown."
  - "BLK-W00-03: Local git HEAD is unborn (0 commits, 0 remotes); deliverables cannot yet be bound to an immutable commit SHA."
release_authorized: false
```

---

## 6. Next Checkpoint

- **Proposed next ticket:** [`PF-W00-T02`](../docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T02.md) (Reconcile original specification against baseline), followed by [`PF-W00-T03`](../docs/design/PkgFlight_Dev_Bundle_20261104/tasks/W00_recovery_and_authority_freeze/PF-W00-T03.md) (Freeze release authority, scopes and implementation contract).
- **Decisions required from maintainer before W01 product coding:**
  1. Confirm whether any prior PkgFlight source or `pkgflight_canonical_specification.md` exists in `~/Documents`, `~/Downloads`, or an external account/host, **or** authorise bootstrapping `/Users/chey/Coding_Projects/PkgFlight` as the new canonical clean-history repository (and its initial commit / remote target).
  2. Resolve the two open design decisions already flagged in [`IMPLEMENTATION_PLAN.md`](../IMPLEMENTATION_PLAN.md#design-decisions-to-reconcile) during W00-T02/T03: `G03` gate ownership (`PF-W02-T04` vs `PF-W03-T02`) and the `init --dry-run` vs `init --apply` CLI write contract.
