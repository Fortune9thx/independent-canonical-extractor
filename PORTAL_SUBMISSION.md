# Portal Submission

Text below is ready to paste directly into the GenLayer Portal submission form.

## Project name

IndependentCanonicalExtractor

## Category

Intelligent Contracts (reusable primitive)

## One-line pitch

A reusable GenLayer primitive that extracts a single, rigidly normalized canonical value from live web evidence under full independent re-execution by every validator.

## Description / Notes (940 / 1000 characters)

> Character count verified with Python `len(s)`, not eyeballed.

```
IndependentCanonicalExtractor is a reusable GenLayer primitive that extracts a single, rigidly normalized canonical value (a number, date, boolean, or short string) from 1-3 live evidence URLs. Every validator independently re-fetches every URL and independently re-runs the extraction from scratch via gl.eq_principle.strict_eq -- there is no hand-written validator that could shallowly check shape instead of truly re-deriving the answer. Deterministic type-specific normalization (decimal formatting for numbers, strict ISO-8601 for dates, canonical true/false, trimmed short strings) is what makes byte-for-byte consensus across independent model runs achievable in practice. Output is forced into a rigid three-field schema -- value, type, sources_used -- with no confidence scores or free text that could drift. No state is written unless every evidence URL was successfully fetched. 30 direct-mode tests pass and genvm-lint is clean.
```

## Deployed contract

- **Network:** GenLayer Testnet Bradbury
- **Address:** `0xEfD0e49c37a3eC544E669869515197155c0bA1Bb`
- **Deploy transaction:** `0x2581ee455799cd1c05041e91be8d7f3b818bc54694980e1cea1c8c1808572e41` (FINALIZED / AGREE / FINISHED_WITH_RETURN)
- **Explorer:** https://explorer-bradbury.genlayer.com/address/0xEfD0e49c37a3eC544E669869515197155c0bA1Bb
- **Live verification:** a real `extract()` call against the Wikipedia Gold article, instruction "the atomic number of gold", `expected_type="number"` — correctly returned canonical value `"79"`. Transaction `0x25b20b0b2d2325ae9f231bff1bad635b9385a7eb4c3c65d8af3fb0c894ec8eb4` (FINALIZED / FINISHED_WITH_RETURN). The deciding round split 5 AGREE / 6 TIMEOUT across 11 validators — five nodes completed their independent fetch-and-extract and agreed byte-for-byte; the rest didn't finish within the round window (real web-fetch + LLM latency, not disagreement over the answer). See `docs/DESIGN.md` §9 for the full observation.

## Repository

https://github.com/Fortune9thx/independent-canonical-extractor

## Key features

- Independent re-execution consensus via `gl.eq_principle.strict_eq` — every validator re-fetches every evidence URL and re-runs the extraction from scratch; no shape-only validator exists to get wrong.
- Rigid, sortable three-field canonical schema (`value`, `type`, `sources_used`) — no confidence scores, percentages, or free text anywhere in the compared/stored output.
- Deterministic, type-specific normalization (number/date/boolean/short_string) is the mechanism that makes strict byte-for-byte consensus achievable across genuinely independent model runs, not just theoretically correct.
- No state write unless every required evidence URL was successfully fetched by every agreeing node.
- `TreeMap[str, str]`-only storage (evidence-based Bradbury reliability constraint, documented in `docs/DESIGN.md`), calldata-safe throughout (no raw floats anywhere).
- 30 passing direct-mode tests, `genvm-lint check` clean, CI running both on every push.

## Evidence of quality

```
$ genvm-lint check contracts/IndependentCanonicalExtractor.py
✓ Lint passed (3 checks)
✓ Validation passed
  Contract: IndependentCanonicalExtractor
  Methods: 4 (3 view, 1 write)

$ gltest tests/direct/test_independent_canonical_extractor.py -v
============================= 30 passed in 2.56s ==============================
```

## Links

- README: see repository root
- Design rationale: `docs/DESIGN.md`
- Rejection-pattern mapping: `docs/WHY_THIS_PASSES_REVIEW.md`
