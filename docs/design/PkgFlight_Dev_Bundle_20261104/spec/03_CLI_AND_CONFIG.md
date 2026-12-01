# 03 — Stable v1 CLI and `pkgflight.toml`

The names below are the **consolidated implementation baseline**. Earlier discussions established the `pkgflight` CLI and `pkgflight.toml`, but the original full CLI file was not recoverable; these exact subcommands must be treated as a design decision, not a claim about an already shipped interface.

## Command contract

| Command | Side effects | Purpose and contractual output |
|---|---|---|
| `pkgflight --version` | none | installed product version; no project code import |
| `pkgflight inspect --repo PATH [--format text\|json] [--output FILE]` | read only; optional explicit report file | Git/project/pyproject inventory, blockers; no project code executed |
| `pkgflight doctor --repo PATH [--config pkgflight.toml] [--format text\|json]` | read only | local configuration and structural readiness; report what cannot be checked without execution |
| `pkgflight plan --repo PATH [--profile pure-python] --output PLAN` | creates named plan file only | planned gates, inputs, risks and proposed commands; safe to review offline |
| `pkgflight check --repo PATH --plan PLAN --output DIR` | runs explicitly configured local commands in isolated work area | source checks, unit checks, evidence and structured outcomes; no publish |
| `pkgflight candidate --repo PATH --plan PLAN --output DIR` | creates immutable dist and report files in explicit output directory | source gate, build, archive scan, installs, seal manifest; no network publish |
| `pkgflight verify --candidate DIR [--format text\|json]` | read only | offline schema/digest/gate/transition verification, non-executing |
| `pkgflight report --candidate DIR [--format text\|json]` | read only | render verified status and missing evidence; report must first invoke verifier |
| `pkgflight init --template REF --destination PATH [--dry-run]` | dry-run by default; writes only after `--apply` | generate reviewed new project via Copier, no merge/publish |
| `pkgflight adopt --repo PATH --output PLAN [--apply]` | default writes plan only; `--apply` gated by reviewed diff | propose minimal changes to existing repo, never rewrite project history |
| `pkgflight sync --repo PATH --output PLAN [--apply]` | default preview only; `--apply` gated by clean worktree | deterministic template version-drift plan and optional Copier update |

**Non-command:** a local `pkgflight publish` is *not* in v1. Publishing is an isolated GitHub Actions workflow consuming a sealed candidate and an approval. This removes a high-risk credential path from the general CLI.

## CLI operational requirements

- Every command supports `--help`, `--format json` (where documented), `--repo` path resolution relative to the invocation directory, and `--no-color` where text UI is coloured in later releases.
- All default standard output is human-readable. JSON output is one complete JSON object and has a declared `schema_version`. Diagnostics go to stderr; no interleaved progress lines in JSON stdout.
- `--output` paths must be explicit for writes. Existing output files/directories cannot be silently overwritten; require intentional `--replace-output`, with root/boundary checks, and never replace a project source file by default.
- Executing tests/build is a distinct trust step from static inspection. `check` and `candidate` must refuse unapproved commands and dirty source for release qualification.
- `--dry-run` is the default for template operations; `--apply` requires reviewed plan digest, clean worktree, safe path set and explicit operator invocation. Never silently fall back to an unsafe action.
- CLI never interpolates shell strings. Commands are `argv` arrays passed with `shell=False`; no reliance on `bash -c` for user-configured gates.
- Timeouts, retries, maximum stderr/stdout and archive limits are explicit bounded defaults recorded in the resulting evidence.

## Exit codes

| Exit | Meaning |
|---|---|
| `0` | requested read-only operation passed, or all relevant required gates qualified |
| `2` | ordinary policy refusal (`BLOCKED`), including skipped required gates |
| `3` | malformed arguments, config or unsupported schema/version |
| `4` | external execution, environment, network or build failure (`INCOMPLETE`) |
| `5` | evidence integrity violation (tamper, hash or schema inconsistency) |
| `6` | forbidden operation or missing authorisation boundary |

No tool returns `0` for a partially performed command; rendering a report about a blocked candidate must signal the blocked state in machine output even when file rendering itself succeeds. `verify` exits nonzero for missing required evidence. A user-invoked `report` can exit `0` on a valid *report rendering* while still reporting an explicit candidate decision of `BLOCKED`; never present its exit code as release qualification.

## Configuration source and precedence

1. Explicit `--config` path inside approved project root.
2. `<repo>/pkgflight.toml`.
3. No implicit user-global or remote policy file. Absence of config is a `doctor` finding and blocks `candidate`, unless a reviewed built-in policy file has been explicitly selected.

Security-sensitive settings (`allow_publish`, credential paths, arbitrary shell execution, unchecked filesystem exclusions) are **not valid keys** in v1 configuration. CI publish authority is external. Unknown keys fail closed. TOML is parsed by `tomllib` with `contracts/pkgflight-config-v1.schema.json` validation after TOML-to-JSON conversion; no dynamic evaluation.

## Example config

See [`../examples/pkgflight.toml`](../examples/pkgflight.toml). Fields:

- `[project]`: exact distribution name; import-smoke paths; approved `requires_python` target list (separately checked against wheel metadata).
- `[policy]`: `profile`, gate IDs that are required, warnings-as-errors flag.
- `[[checks.commands]]`: stable unique ID, argv array, timeout, required flag. Repository-authored commands execute only after the trust boundary is confirmed.
- `[artifacts]`: allowlisted include paths, forbidden patterns, expected wheel root package content, size limits; no `**`-style exclusion that suppresses uninspected secrets silently.
- `[release]`: immutable intended tag, public project name, explicit environments, `require_human_approval=true`.

## Planned dependency strategy

Base runtime: Python `>=3.11` and `packaging`; command parsing and TOML use stdlib. Optional template extra installs Copier. Build runner dependencies are explicit developer/CI tooling, not mandatory for `import pkgflight`. Test `pip install --no-deps` only when testing intentional no-dependency functions, and separately verify a normal minimal install and extras. Advertised Python versions must correspond to actual CI results; initial qualification matrix is 3.11–3.13, with additional interpreters enabled only on passing evidence.
