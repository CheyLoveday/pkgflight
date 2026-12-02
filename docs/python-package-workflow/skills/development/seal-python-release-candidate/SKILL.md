---
name: seal-python-release-candidate
description: Bind already verified Python distributions and their evidence into an immutable release candidate that can be independently checked at handoff. Use for exact-byte custody and reviewer replay. Build, publishing and registry readback have separate entry points.
---

# Seal a Python release candidate

## When to use

Use when custody or independent release review needs a durable binding between qualified files and their receipts.

## Inputs

Use the exact release files, observed results for required checks, source identity, policy or approval inputs required by the project and an artifact destination. Use the project's existing candidate format and verifier where available.

## Procedure

1. Confirm file identity and required qualification receipts. Check that each receipt binds the source, files and coverage it claims. Record missing and adverse results explicitly before advancing.
2. Follow [candidate custody and replay](runbooks/candidate-custody.md). Capture candidate identity and file hashes at handoff. If a sealed bundle is required, use the selected manifest format and recheck the bytes at the point the completed bundle becomes visible.
3. Give the reviewer retained files and a separately trusted expected identity. Request a checkout-free replay when required by the release contract. Use the [candidate receipt](assets/candidate-receipt.md) as a handoff template when the project has no equivalent.

## Outputs

Return the candidate or receipt, a durable locator, independent expected identity, verification result and outstanding approval and registry steps.

## Verification

A changed file or missing required receipt must prevent qualification on the original candidate ID.

## Stop

Stop at reviewer-ready custody or the first missing requirement.
