# Establish the package contract

## Recover the current contract

1. Identify the repository root and source revision, or the chosen empty destination. Find the metadata and version authority, backend, package discovery, manifests, console scripts, import paths, resource loading and tests used by current callers. Inspect installed metadata or releases already available to the task. Keep unavailable release history marked unknown.
2. Read the effective project metadata. Capture distribution name, import names and namespaces, the version provider, `requires-python`, runtime dependencies, optional extras and markers, entry points, readme and license metadata. Keep build requirements and development tools distinct from runtime requirements. Compare names and versions using packaging normalization where applicable. [PyPA project metadata](https://packaging.python.org/en/latest/specifications/pyproject-toml/) · [Core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/)
3. Decide what goes into each file and what a consumer must be able to do. Record required package data, including typing markers when promised, and required README or license files. Name the minimum supported environment and the Python/OS/architecture cells the project actually intends to exercise. For a library, name a minimal public API call. For a CLI, name the installed command and a meaningful invocation.

## Make the first package slice

Keep a working backend for an existing project. In a greenfield pure-Python package, choose a maintained backend that supports its needs, make its build requirements explicit, and consider `src/` layout to reduce accidental checkout imports. Native extensions, namespace layout and backend-managed versioning each need their own actual configuration and source inputs. Preserve Git metadata or provide the backend's supported exported version inputs if it requires them. [PyPA layout comparison](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/) · [Build backends](https://build.pypa.io/en/stable/explanation/build-backends.html)

When changing an existing package, map the migration to actual callers and retain a check for a plausible regression, such as a renamed console entry point, an omitted resource or a different version inside an sdist. Record an unresolved migration decision before changing that interface. Use a small working module, its resource and one entry point for a starter project when the intended use calls for them.

Hand the [contract](../assets/package-contract.md) and source snapshot to the build. A backend hook, dynamic import or template hook runs project code. Carry that work into an authorised execution environment after static review.
