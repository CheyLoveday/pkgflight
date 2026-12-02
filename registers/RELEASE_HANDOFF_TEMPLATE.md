# Review one sealed candidate

Use one candidate ID and its two original distributions per request. Record the
full Git commit, source-tree digest, exact version tag, raw config and resolved
policy digests, G00–G13 outcomes, and both filenames, sizes and SHA-256 values.
The `pkgflight.reports.release_handoff` function builds this packet from an
offline-verified candidate, independent TestPyPI readback and a fetched custody
archive. A mock receipt produces `MOCK_REVIEW_READY`.

## Verify custody and the staged pair

1. Record the GitHub repository, workflow run ID, numeric artifact ID, archive
   SHA-256 and provider expiry. Require the archive to remain available through
   the declared review window. If it will expire first, obtain a new candidate
   and a new decision. Use the numeric artifact ID, because the download
   redirect is temporary. The fetch identity needs Actions read access.
2. Retrieve the exact artifact metadata and ZIP from a reader account with
   access to the repository. Replace the shell variables below with the packet's
   values. Compare the API's `digest` and `expires_at` to the packet and compute
   the ZIP's raw digest.

   ```sh
   gh api "repos/$repo/actions/artifacts/$artifact_id" \
     --jq '{id, digest, expires_at, run: .workflow_run.id}'
   gh api "repos/$repo/actions/artifacts/$artifact_id/zip" > candidate.zip
   shasum -a 256 candidate.zip
   ```

3. After path-safe ZIP validation, open the checked bundle in a clean directory
   with no source checkout. Verify the recorded candidate ID and inspect its
   lifecycle report.

   ```sh
   pkgflight verify --candidate /physical/path/to/bundle \
     --expected-id "$candidate_id" --format json
   pkgflight report --candidate /physical/path/to/bundle \
     --expected-id "$candidate_id" --format json
   ```

4. Compare the wheel and sdist filenames, lengths and SHA-256 values against the
   completed TestPyPI readback. Download each exact listed file individually
   from the TestPyPI file host to reproduce the raw SHA-256. Check the listed
   digest separately. Keep dependency installation separate from TestPyPI.
   Re-observe the exact `v{version}` tag and its commit before protected
   promotion. Apply the signed-tag policy when the repository requires it.

## Human decision

Leave the following fields empty until the protected GitHub environment
provides the decision. A form entry by itself is review information.

| Field | Value |
| --- | --- |
| Candidate ID | |
| Reviewed Git SHA | |
| Reviewer | |
| Decision | |
| Approval reference and workflow run | |
| Checked artifact retention through | |

The promotion job must compare the protected approval and retained artifact
bytes with the candidate ID and commit reviewed above.

Reviewed against the [GitHub Actions artifact API](https://docs.github.com/en/rest/actions/artifacts)
and [Warehouse release JSON API](https://docs.pypi.org/api/json/) on 2 December 2026.
