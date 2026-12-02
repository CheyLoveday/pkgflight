---
name: define-python-package-contract
description: Establish the packaging contract for a new or existing Python distribution, including metadata, backend, version, installed interfaces and support. Use before scaffolding or migrating packaging. Route an already-defined build to build-python-distributions.
---

# Define a Python package contract

## When to use

Use when the package's installed public interface, metadata or build configuration needs to be established or changed.

## Inputs

Read the selected repository or greenfield brief, existing packaging files, public callers, version or release conventions and supported deployment targets. Confirm write scope before scaffolding or migrating.

## Procedure

1. Start with static evidence. Read `pyproject.toml`, relevant backend configuration, manifests, source layout, scripts, tests and existing release files. Record dynamic metadata and its provider as unresolved until an appropriate later build resolves it.
2. Read [package setup and migration](runbooks/package-setup.md) for the decisions to preserve or make. Record distribution and import names separately, one version authority, supported environments, intended contents and concrete installed-use checks. Use the [contract template](assets/package-contract.md) if a written handoff is useful.
3. When implementation is requested, preserve compatible public surfaces and make the smallest working package slice. Use the project's backend and layout if they meet its needs. Select a starter backend or `src/` layout for a new package according to its requirements.

## Outputs

Return the package contract, any requested source changes and the next check.

## Verification

Trace each declared entry point, metadata field and required resource to its owning source. Preserve a legitimate difference between install name and import name. Flag incompatible changes or unknown version and target facts before claiming a complete contract.

## Stop

Stop after the defined contract or requested source changes. Release and registry actions require their own scope.
