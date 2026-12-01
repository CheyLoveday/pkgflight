# GitHub Actions reference DAG (design pseudocode, NOT deployable YAML)

```text
source-checks (event: PR/main, permissions: contents:read)
  ├─ static policy / safety / test / type
  └─ no secrets; no id-token:write

release-candidate (authorised ref, permissions: contents:read)
  ├─ checkout exact SHA; require clean subject
  ├─ run source gate matrix
  ├─ build sdist and wheel once, by default wheel from sdist
  ├─ inspect archive and install both in clean envs
  ├─ create candidate manifest and G00-G12 receipts
  ├─ independent offline verify from artifact in separate job
  └─ archive sealed artifact + SHA + immutable workflow artifact locator

stage-testpypi (protected testpypi environment; id-token:write ONLY here)
  ├─ download exact candidate artifact; verify no source/build step
  ├─ upload same wheel/sdist with official trusted publish action
  ├─ download exact files from index; compare SHA; G13
  └─ append staging witness, or INCOMPLETE on partial/conflict

publish-pypi (protected pypi environment, required HUMAN approval;
              id-token:write ONLY here)
  ├─ inspect observed G13 and approval for same candidate SHA
  ├─ re-download identical CI artifact; offline verify / rehash
  ├─ NO checkout, build, tests or arbitrary scripts from source
  ├─ upload exact immutable wheel/sdist with official trusted publish action
  ├─ download and hash PyPI exact files; G15
  └─ append publication witness or leave PUBLICATION_INCOMPLETE
```

## Non-negotiable workflow properties

- `pull_request_target` with untrusted checkout is forbidden in privileged paths.
- No secrets or OIDC in PR/source test jobs; publishing identities separate by registry and environment.
- Action references pinned to reviewed commit SHA, not dynamic tags. Actual SHAs must be selected at implementation and audited, not invented in this reference.
- Human protection is a repository environment setting **outside** source control; code-only review cannot attest it exists. W07-T04 must read back configured environment rules as part of release readiness.
- CI artifact retention/immutability is independently verified. If expired, the old candidate cannot be rebuilt and treated as the original.
- Producing an attestation is not proof that project tests passed. Passing tests is not proof of honest publisher identity. Verify each claim in its own layer.

## PyPI reference

https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/
