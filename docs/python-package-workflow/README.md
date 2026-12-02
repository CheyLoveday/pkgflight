# Build and qualify a Python package

Define the package's public contract, build a wheel and source distribution from a known source snapshot, then check that users can install and use each file. For projects with release controls, preserve those exact bytes through review, upload and registry readback.

## Start here

- **New package or packaging migration** → [Development waves](runbooks/package-development-waves.md) and [define the package contract](skills/development/define-python-package-contract/SKILL.md).
- **Local build** → [Build distributions](skills/development/build-python-distributions/SKILL.md) and [verify the two distribution files](skills/development/verify-python-distributions/SKILL.md). Existing contracts and valid artifacts can satisfy earlier steps.
- **Release candidate** → [Seal the candidate](skills/development/seal-python-release-candidate/SKILL.md) when the project needs a portable evidence bundle. For an approved registry operation select [publish](skills/development/publish-python-distributions/SKILL.md) or [readback](skills/development/verify-python-index-release/SKILL.md) according to the task.
- **Review the extraction and its evidence** → [What PkgFlight taught us](PKGFLIGHT_REVIEW.md) and [pilot checks](TESTING.md).

The worked path is for one pure-Python distribution with one wheel and one sdist. For native wheels, multiple distributions, platform-specific dependencies or a non-Warehouse index, supply the project's actual artifact matrix, tools and target contract before using that part of the workflow.

## Skills to pilot

| Skill | Outcome | Start with |
| --- | --- | --- |
| [define-python-package-contract](skills/development/define-python-package-contract/SKILL.md) | A recorded packaging contract and, when requested, a bounded starter or migration | Existing source or a chosen greenfield target |
| [build-python-distributions](skills/development/build-python-distributions/SKILL.md) | A fresh, named artifact set and a build receipt | Reviewed source, backend and build inputs |
| [verify-python-distributions](skills/development/verify-python-distributions/SKILL.md) | Archive, metadata and installed-use results bound to the files | Exact artifacts and the expected package contract |
| [seal-python-release-candidate](skills/development/seal-python-release-candidate/SKILL.md) | A candidate identity, exact file inventory and replayable qualification evidence | Verified distributions and any required source or policy evidence |
| [publish-python-distributions](skills/development/publish-python-distributions/SKILL.md) | An upload attempt receipt for one approved registry target and artifact set | Approved bytes, target and configured publication identity |
| [verify-python-index-release](skills/development/verify-python-index-release/SKILL.md) | A readback receipt comparing each downloaded file to independently supplied expected bytes | Exact registry target, version, filenames, lengths and digests |

## Reuse from ODskills

| Existing skill | Use it when |
| --- | --- |
| `plan-development-work` | Turning the package scope into tickets, dependencies, wave exits or a review brief. |
| `functional-core-design` | Separating package behaviour from CLI, filesystem, subprocess or network effects. |
| `select-code-tests` | Choosing behavioural coverage, platform cells or a minimal regression test. The packaging skills carry the artifact checks. |
| `debug-code-systematically` | Isolating an unclear failure in resolution, build, installation or the caller path. |
| `review-code-change` | Reviewing the actual diff and its evidence before accepting the change. |
| `prepare-development-handover` | Passing the actual source, artifact/evidence pointers and next decision to another session. |
| `chey-skill-creator` and `skill-tester` | Revising these skill sources and evaluating their selection, application and scope. |

Each experimental draft follows the ODskills canonical source layout at `skills/development/<id>/`. Its `SKILL.md` is the entry point, `metadata.yaml` supplies library metadata, and a `runbooks/` or `assets/` file opens when the task calls for it. Each skill folder can travel on its own. The workflow above is a reader map. [Pinned catalogue used in the original handover](https://github.com/CheyLoveday/odskills-public/blob/6b9dbaa762a27e889798e5a7deefa27144c95f3d/catalogue/skills.md)
