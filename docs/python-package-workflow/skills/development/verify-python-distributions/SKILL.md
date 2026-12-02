---
name: verify-python-distributions
description: Qualify existing Python wheel and source distribution files by archive and metadata inspection and separate clean-install checks of the shipped interfaces. Use on exact artifact paths. Registry readback uses verify-python-index-release.
---

# Verify Python distributions

## When to use

Use to inspect built artifacts or qualify their installed interfaces on specified targets.

## Inputs

Use the exact file paths and digests, the expected package contract, the per-artifact Python/platform cells, executable trust, and permitted dependency inputs. Static inspection can proceed when install or execution is outside scope.

## Procedure

1. Apply [archive and metadata checks](runbooks/archive-and-metadata.md). Match file identity, metadata, content and reporting to the contract. Inspect archives as data before extracting or installing.
2. When installed qualification is requested, apply the [clean-install matrix](runbooks/clean-installs.md). Keep wheel and sdist runs separate, use the requested input files by absolute path and run the installed interface out of tree with a clean import path. Capture actual checks for each required cell.
3. Include a plausible bad artifact or known failing installed case where the qualification needs a discriminating control. A valid `RECORD` and a successful install can still leave a required API, CLI or resource unavailable. Use `select-code-tests` if the behavioural probe needs design.

## Outputs

Return per-file archive and metadata observations and per-cell install and invocation outcomes, with input hashes, commands, versions and evidence.

## Verification

Required steps need observable success. Record unattempted cells as unrun or blocked, and distinguish those from a tested failure.

## Stop

Stop at qualification of the supplied files or a precise gap.
