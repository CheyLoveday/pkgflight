# Exact candidate release decision template

```yaml
project: UNRESOLVED
package_name: UNRESOLVED
intended_version: UNRESOLVED
source_git_sha: UNRESOLVED
source_tag: UNRESOLVED
pkgflight_policy_sha256: UNRESOLVED
candidate_id: UNRESOLVED
wheel_sha256: UNRESOLVED
sdist_sha256: UNRESOLVED
required_gates_passed: []
missing_required_gates: []
testpypi_readback_receipt: UNRESOLVED
independent_verifier_receipt: UNRESOLVED
human_review_environment: pypi
human_reviewer: UNRESOLVED
explicit_scope: UNRESOLVED
decision: HOLD     # permitted: HOLD or GO; NOT a publish operation
production_publish_action_taken: false
pypi_readback_receipt: NOT_APPLICABLE
remaining_blockers: []
```

Human release approval and actual publication are separate events. The completed form is not a cryptographic signature, a GitHub environment approval or a substitute for verified CI permissions and PyPI readback.
