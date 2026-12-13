# Proposed bounded metadata extension

Review date 13 December 2026. The v1 freeze accepts static PEP 621
versions. This proposal admits a second source form for the same literal
value. It leaves other dynamic version sources outside the profile.
The opt-in configuration `pkgflight-config/v1.1` adds CPython 3.14.11 to the interpreter matrix. Adoption and
protected publication require their own approval and evidence.

[PEP 621 metadata](https://packaging.python.org/en/latest/specifications/pyproject-toml/#dynamic)
classifies a version supplied by the backend as dynamic even when its
source is a constant. The default [Hatch regex version source](https://hatch.pypa.io/latest/plugins/version-source/regex/)
reads a configured file. I checked the installed Hatchling 1.31.0
implementation in `version/source/regex.py` and `version/core.py`.
It searches in multiline mode and takes the first matching assignment.

The proposed inspection accepts only that pinned backend, one tracked
regular file at `src/<module>/__about__.py`, and one double-quoted,
canonical three-part numeric version. An optional single-line module
docstring is allowed. The bounded reader rejects symlinks and files above
4096 bytes. No target code runs at inspection. Invalid inputs, custom
patterns, VCS sources, multiple assignments and computed values fail.
The existing clean-source, tag, runtime inventory, metadata, installation,
receipt and approval checks still apply.

The [setup-python release manifest](https://github.com/actions/python-versions/blob/main/versions-manifest.json)
listed 3.14.11. The hash list adds CPython 3.14 macOS arm64 and Linux
x86-64 wheels from the [rpds-py 2026.9.1 file list](https://pypi.org/project/rpds-py/2026.9.1/#files).
The fourth cell uses the existing read-only hosted workflow and 15-minute
job timeout. All four jobs [passed on the initial proposal](https://github.com/CheyLoveday/pkgflight/actions/runs/49096071715).
Source qualification additionally requires an explicit v1.1 policy and
a tracked version file belonging to a declared import target. Static
inspection can report the version without granting either gate. The untagged ExactCIs
candidate changes from a metadata refusal to a missing-tag refusal.
No adopter promotion or registry operation is part of this change.
