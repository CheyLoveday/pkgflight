# Disposable TestPyPI G13 acceptance

This isolated staging branch freezes one synthetic wheel and sdist built by
PkgFlight at `ef36f559932f45f98fc8264d4fb02248c809bcfb`. The disposable
distribution is `pkgflight-g13-cheyloveday-20261202==0.1.0`. The fixture
starts from `tests/fixtures/good-pure` and uses a single Python 3.12.3
cell. Its local synthetic source commit is
`a9f7c22477bfb4fbfe19e474e990ff0cceeceec1`. The synthetic repository
locator is under `example.invalid`.

| Evidence | SHA-256 |
| --- | --- |
| Candidate ID | `d6bae235995fa323ad9ce18eb13100490f7bbeba5582c3d7769dced1f146d3ef` |
| Candidate manifest | `dc42cee296efefa65d9bee2da5a9c1bbfb8e18c83b9107156ce35d72aa177b48` |
| Sealed candidate archive | `57a48c3c346ee9c5c273155507c8e78bca68769d0c3e99a1547a8ba15fbeecb3` |
| Sdist (1,215 bytes) | `1470f2382177995026622ce5eec3ec7a1081a4aedbafccca1dda994487554ea1` |
| Wheel (1,932 bytes) | `0e21b099676806c934e4181f3aa3fda2665115ec2f408dc2ab3163180187358f` |

The branch workflow reruns G12 on Ubuntu 24.04, then stores the pair
as an immutable Actions artifact for seven days. The separate publish job
gets OIDC permission only on the first attempt of the exact staging tag. The
GitHub environment also enforces that exact tag. It checks the downloaded
artifact ID, transfer digest and the two frozen file digests before it requests
a TestPyPI upload. The PyPA action uses its default metadata checks and rejects
duplicates. Attestations are disabled for this single disposable upload. The
unprivileged G13 job reads the index independently even after a publish
failure, and preserves its readback result for 30 days.

Pending Trusted Publisher fields on TestPyPI:

| Field | Value |
| --- | --- |
| PyPI project name | `pkgflight-g13-cheyloveday-20261202` |
| Owner | `CheyLoveday` |
| Repository name | `pkgflight` |
| Workflow filename | `stage-testpypi.yml` |
| Environment | `testpypi` |

The 2026-12-02 provider checks confirmed the exact tag deployment rule and
HTTP 404 for the disposable project before publishing. The branch push
qualifies the candidate without an upload. Tag creation remains pending
authenticated TestPyPI registration. If an upload fails, read back the exact
version before any recovery. A partial or conflicting pair stops the trial.
This one-off trial does not close the W07 release candidate CI task.

The first tagged run verified G12 and the exact on-runner files. TestPyPI
rejected the OIDC exchange with `invalid-publisher` before upload. The account's
Pending publishers list was empty at inspection. The retry uses the same
candidate, distribution files, workflow filename, and environment. Its exact
trigger is `pkgflight-g13-stage-20261202-retry`.
[Initial tag run](https://github.com/CheyLoveday/pkgflight/actions/runs/46817123561)

Provider documentation checked 2026-12-02.

- [Pending TestPyPI publisher fields](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
- [GitHub branch and tag environment rules](https://docs.github.com/en/rest/deployments/branch-policies)
- [Actions tag push triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)
- [Upload artifact v7.0.2](https://github.com/actions/upload-artifact/tree/v7.0.2)
- [Download artifact v8.0.2](https://github.com/actions/download-artifact/tree/v8.0.2)
- [PyPA publish action v1.14.3](https://github.com/pypa/gh-action-pypi-publish/tree/v1.14.3)
