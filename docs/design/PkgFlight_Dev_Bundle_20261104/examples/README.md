# Schema examples — structural only

`pkgflight.toml` illustrates syntax. `candidate.example.json` and `publication.example.json` deliberately contain **fabricated identifiers, hashes and release observation values** for schema tests only. They are **not valid release evidence** and must not pass a real offline file-integrity verifier. The example publication has `observation: incomplete`, not `verified`.

`contracts/*.schema.json` describe structure. Cross-field invariants (candidate_id recomputation, unique role, relative-path safety, gate completeness, exact remote hash match) **cannot be discharged by JSON Schema alone** and require independent deterministic validator tests.
