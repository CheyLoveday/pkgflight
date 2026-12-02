---
name: build-python-distributions
description: Build wheel and source distribution files from a reviewed Python project with isolated build dependencies and an exact artifact receipt. Use for artifact production or a scoped rebuild comparison. Route installed-use qualification to verify-python-distributions.
---

# Build Python distributions

## When to use

Use to produce distribution files from source or compare repeat builds of the same source.

## Inputs

Use the selected source identity, intended artifact set, Python and backend requirements, trusted dependency source, execution allowance and fresh output location. Read an existing build receipt when resuming.

## Procedure

1. Match the prepared tree to the reviewed source. Preserve the backend's required version inputs. Check the tool version and options against its official documentation. Treat package builds as execution of project and dependency code.
2. Follow the [isolated build runbook](runbooks/isolated-build.md). For the one-wheel pure-Python case, build the sdist and build the wheel from it using the frontend's verified default path. Follow the project's matrix and selected tooling for other artifact sets.
3. Write a receipt for the exact outputs. Record the artifacts even when a failed attempt leaves partial files, and keep that attempt's outcome visible. Read [rebuild comparison](runbooks/rebuild-comparison.md) only for a requested repeatability check.

## Outputs

Return source, commands, versions, dependency inputs, outcome and per-file filename, length and raw SHA-256.

## Verification

Compare fresh output to the expected set and reject stale, missing or unexpected files. A failing build or an incomplete set cannot be handed off as a successful build.

## Stop

Stop at the build receipt and files, ready for artifact verification.
