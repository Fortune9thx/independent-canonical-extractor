# Changelog

All notable changes to this project are documented in this file.

## [1.1.0] - 2026-08-20

Security-hardening pass, from a hostile self-audit run cold against the deployed v1.0.0 contract.

- **Fixed:** an unbounded-output amplification in `_normalize_number` — `decimal.Decimal` applies no exponent limit at parse time, so an attacker/model-supplied string as short as `"1e999999"` could force a validator-crashing million-character formatted output, independently on the leader and every validator. Added a raw-length cap and a magnitude cap on the parsed value's `.adjusted()` exponent, checked before the expensive format call.
- **Fixed:** `_normalize_date`/`_normalize_boolean` given matching defensive raw-input length caps.
- **Fixed:** replaced the fragile first-`{`-to-last-`}` JSON extraction with `_iter_balanced_json_objects`, a proper depth-tracking, string-escaping-aware scanner robust against stray braces in model prose or echoed evidence text.
- **Added:** `get_canonical(extraction_id) -> str` view method — returns the bare `{value, type, sources_used}` object alone, byte-identical to what `strict_eq` actually compared, closing a literal-schema-fidelity gap.
- **Changed:** `_normalize_short_string` now rejects overlong input instead of silently truncating it, consistent with every other normalizer's fail-closed posture.
- **Changed:** evidence-URL deduplication now case-normalizes only the scheme+host portion (RFC 3986), so same-host-different-case duplicates are caught without conflating genuinely distinct case-sensitive paths.
- **Fixed (docs):** the README integration example called the `extract` write method through a read-only cross-contract `.view()` proxy, contradicting its own next sentence. Rewritten as two explicit steps.
- **Corrected (docs):** README/DESIGN language claiming validator "supermajority" agreement was replaced with an accurate description of what `strict_eq` guarantees (every AGREE vote is independently re-derived) versus what it doesn't control (round participation, a protocol-level matter) — the contract's own live-verification transaction settled with a minority (5 of 11) completing verification in time, and the docs now say so.
- **Documented:** a new, previously-unstated limitation — independent re-execution cannot compensate for evidence whose real-world content changes between validators' fetches (relevant to live price/score sources); see `docs/DESIGN.md` §7.
- **Added (from comparative review against accepted Portal submissions):** `list_extraction_ids() -> DynArray[str]` view method, backed by a new `extraction_ids: DynArray[str]` storage field, so extractions can be enumerated without already knowing an instruction string.
- **Added:** `genvm-lint validate` as its own explicit CI step, alongside `genvm-lint check`.
- **Investigated and declined:** typed `TreeMap[str, DataclassType]` storage, after live-verifying the constraint that originally ruled it out appears fixed on Bradbury. Kept `TreeMap[str, str]` — the verified fix covers flat-field records, not this contract's actual need (a `list[str]` field nested in a dataclass in a `TreeMap` value), and rewriting storage same-day risked introducing a new defect. See `docs/DESIGN.md` §5.
- Test suite grown from 30 to 44 direct-mode tests to cover all of the above; `genvm-lint check` remains clean.

## [1.0.0] - 2026-08-20

Initial release.

- `extract(evidence_urls, extraction_instruction, expected_type)` — independently re-executed, rigidly normalized canonical value extraction via `gl.eq_principle.strict_eq`.
- `get_extraction`, `get_latest_for_instruction`, `get_extraction_count` view methods.
- Deterministic normalization for `number` (decimal, no float), `date` (strict ISO-8601), `boolean`, and `short_string` types.
- 30 direct-mode tests; `genvm-lint check` clean.
- CI workflow running lint + tests on every push.
