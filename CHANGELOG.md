# Changelog

All notable changes to this project are documented in this file.

## [1.0.0] - 2026-08-20

Initial release.

- `extract(evidence_urls, extraction_instruction, expected_type)` — independently re-executed, rigidly normalized canonical value extraction via `gl.eq_principle.strict_eq`.
- `get_extraction`, `get_latest_for_instruction`, `get_extraction_count` view methods.
- Deterministic normalization for `number` (decimal, no float), `date` (strict ISO-8601), `boolean`, and `short_string` types.
- 30 direct-mode tests; `genvm-lint check` clean.
- CI workflow running lint + tests on every push.
