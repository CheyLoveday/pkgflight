---
name: verify-python-index-release
description: Verify an exact Python registry release by retrieving each expected distribution file and comparing raw bytes to an independently recorded inventory. Use for TestPyPI or PyPI readback and partial-upload diagnosis. Upload requests use publish-python-distributions.
---

# Verify a Python index release

## When to use

Use to establish what bytes a registry currently serves for a named release or to diagnose an incomplete upload with read-only access.

## Inputs

Use the selected registry, normalized name and exact version, independently supplied expected filenames, lengths and digests, required listing policy and permitted read access. Use the target's documented API and artifact hosts.

## Procedure

1. Look up the exact release and match records by filename. Use [exact-version index readback](runbooks/exact-version-readback.md) for PyPI and TestPyPI. Record mismatched, duplicate, unexpected or absent files under the selected contract.
2. Download each expected file from the permitted endpoint into a fresh destination, without installing it. Hash raw bytes and compare with the trusted inventory and any required listed digest. Record listing and download results separately.
3. Apply bounded retry when eventual visibility or a transient service response is plausible. Close a successful result only when every required file agrees. Retain the observed partial state if a file is unavailable after the bound.

## Outputs

Return a per-file observation with URL, time, expected and observed size and SHA-256, and the outcome.

## Verification

Missing or conflicting bytes must prevent a verified result. A valid complete release must pass.

## Stop

Stop at a read-only receipt or a precise unavailable result.
