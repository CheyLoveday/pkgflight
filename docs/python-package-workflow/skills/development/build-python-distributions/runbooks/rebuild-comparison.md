# Compare repeat builds

Use this when byte repeatability matters to the requesting project or a build varies unexpectedly.

1. Bind both attempts to the same reviewed source and verified build procedure. Record runner, architecture, Python, frontend, backend, dependency file hashes, compressor and relevant environment. Use the same locale, time zone and `SOURCE_DATE_EPOCH` where the selected tools support those inputs. Vary one input at a time if the claim is about paths, users, hosts or runners.
2. Run from independently prepared source trees with fresh outputs and comparable dependency inputs. Compare complete filename sets and raw SHA-256 per file. On a mismatch inspect normalized member names, member payloads and archive metadata separately to identify what changed. Keep both raw artifact receipts.
3. Limit the result to tested inputs and artifacts. If only the wheel matches, record the sdist mismatch. If content matches but archive bytes differ, record both observations. Scope any acceptance decision to the project's actual requirements. [SOURCE_DATE_EPOCH specification](https://reproducible-builds.org/docs/source-date-epoch/)
