# Plan Python package work in waves

Use this when the package work crosses multiple deliverables. For a small change, record the affected contract and check the resulting files in one task. Start at the first missing input.

## Intake

1. Record the desired endpoint, such as an installable local library, a handoff candidate, a disposable staging test or a named registry release. Identify the repository, immutable revision or archive digest, user work to preserve and permitted effects. Mark inaccessible source or release history as unknown.
2. Inventory the existing package config, users, release history available in scope, tests, entry points and dependency/target matrix. Preserve an original input bundle separately when reconciling recovered source with a proposed design.
3. Use `plan-development-work` to turn the missing outputs into tickets. Give each ticket an observable result, predecessors with reasons, owned paths, a public check, a discriminating failure case and a stop condition. A passing prior receipt can satisfy a prerequisite if its source, artifact and scope still match.

## Reusable checkpoints

| Increment | Prerequisites | Exit and handoff |
| --- | --- | --- |
| Contract and smallest working slice | Source authority or a chosen greenfield target | Approved package contract, public entry points and a small working path. Run source checks as the project requires and record the reviewed revision. Use [define-python-package-contract](../skills/development/define-python-package-contract/SKILL.md). |
| Build the artifact set | Reviewed source and build inputs | Fresh files named in a build receipt with lengths and hashes, known frontend/backend and actual exit. Use [build-python-distributions](../skills/development/build-python-distributions/SKILL.md). |
| Qualify the delivered files | Exact files and expected metadata, contents and caller behaviour | Archive and metadata records, plus required clean install cells. Review the diff, independent expected results and any missing evidence. For local packaging this is the usual stop. Use [verify-python-distributions](../skills/development/verify-python-distributions/SKILL.md). |
| Prepare custody and review | Qualified files and project release requirements | A retained file inventory, bound gate evidence and a reviewable release handoff. Use [seal-python-release-candidate](../skills/development/seal-python-release-candidate/SKILL.md) when a sealed bundle or independent replay is required. |
| Stage or release | Approved target, approved bytes and target-specific authority | Upload attempt, exact-version readback and any required maintainer decision or retention record. Stage first only when the project calls for it. Use [publish-python-distributions](../skills/development/publish-python-distributions/SKILL.md) and [verify-python-index-release](../skills/development/verify-python-index-release/SKILL.md). |

## Work and review

- Keep independent tickets ready to proceed when inputs are stable and writes are disjoint. Merge dependent changes in order when using stacked PRs. Retest on the integrated source when the merge changes its evidence binding.
- Select `functional-core-design` when a new effect boundary needs design, `select-code-tests` for risky coverage choices, `debug-code-systematically` for ambiguous failures, and `review-code-change` on the actual diff. Use `prepare-development-handover` for a resumable checkpoint with the real repository and evidence paths.
- Track source checks, archive checks, installed use, repeatability, custody, upload and registry readback at their own boundaries. For each required check keep the input identity, exact command or provider run, environment, timestamps, exit or observed response and evidence location. Mark gaps as failed, blocked, unrun or justified inapplicable as appropriate.
- Record the next allowed action with its owning input. Packaging success, approval to publish and external availability each need their own record when they are in scope.

For platform work, read the current official docs and the pinned tool or action source before implementing. Capture the date, versions, defaults and supported runner or plan, privileges, timeout/retry/cleanup behaviour and remaining real-platform checks in the relevant delivery record.
