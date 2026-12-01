# Bundle-level QA (documentation structure only)

This design package includes a reproducible **documentation consistency** check, not implementation verification. The following were run at bundle creation:

- [x] 11 wave IDs enumerated and sorted.
- [x] 47 task IDs unique; each task has dependency ID references to earlier tasks and bounded scope.
- [x] All task files contain objective, requirements, positive/negative acceptance tests, named outputs and mandatory evidence-backed completion checklist.
- [x] G00–G15 registry has exactly 16 rows, each with a valid task owner.
- [x] PF-I01–PF-I16 traceability register has 16 invariant rows.
- [x] Four JSON Schemas parsed and validated with `jsonschema` Draft 2020-12.
- [x] Sample TOML and JSON structures validated; synthetic candidate subject ID independently recomputed.
- [x] Markdown links resolved within this bundle.
- [x] Every file is content-hashed in `bundle_manifest.json` (generated after this note).

**Not checked:** any implementation source code, PyPI distribution state, real CI permissions, actual adopter source repos, live package index uploads, manual approver configuration or cryptographic signatures. These are intentionally mapped into W00–W10 tickets.

Recheck after copying the folder:

```bash
python tools/validate_bundle.py
```

If any edit changes file hashes, regenerate `bundle_manifest.json` after verifying the change; avoid modifying the archived baseline in place.
