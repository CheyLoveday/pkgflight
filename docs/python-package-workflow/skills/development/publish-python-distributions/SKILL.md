---
name: publish-python-distributions
description: Attempt an authorised Python distribution upload of an exact approved artifact set to a specified registry. Use for disposable staging or an approved release with the configured publisher. Use verify-python-index-release for read-only confirmation.
---

# Publish approved Python distributions

## When to use

Use when the task calls for an upload to one named registry or reconciliation of a previous upload attempt before retry.

## Inputs

Use the explicit target registry, distribution name/version, exact file list and digests, release authority, pinned workflow or upload mechanism and required evidence. Reuse the project's configured publisher and any valid approval already supplied.

## Procedure

1. Recheck the candidate and target binding before upload. For GitHub Actions and PyPI or TestPyPI, read [Trusted Publishing and retry reconciliation](runbooks/trusted-publishing.md). Validate the selected mechanism's current and pinned behaviour before changing configuration.
2. Use a publishing job or process that receives only the approved distribution files. Run the approved workflow or command once and retain its observed outcomes. Route ambiguous or partial results to per-file reconciliation and apply the original target and authority to any retry decision.
3. Pass the attempt receipt and immutable expected inventory to `verify-python-index-release` if registry confirmation is required. Carry dissemination or production decisions through the consuming project's approval process.

## Outputs

Return the target, candidate, job or command identity and each observed attempt result.

## Verification

A target, authorization or file mismatch stops the attempt. Record missing provider setup as a blocker and partial or ambiguous sends as unresolved until observed.

## Stop

Stop at the upload receipt, with readback recorded separately.
