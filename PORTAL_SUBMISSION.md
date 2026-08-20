# Portal Submission

Text below is ready to paste directly into the GenLayer Portal submission form.

## Project name

IndependentCanonicalExtractor

## Category

Intelligent Contracts (reusable primitive)

## One-line pitch

A reusable GenLayer primitive that extracts a single, rigidly normalized canonical value from live web evidence under full independent re-execution by every validator.

## Description / Notes (949 / 1000 characters)

> Character count verified with Python `len(s)`, not eyeballed.

```
IndependentCanonicalExtractor is a reusable GenLayer primitive that extracts a single, rigidly normalized canonical value (number, date, boolean, or short string) from 1-3 live evidence URLs. Every validator independently re-fetches every URL and re-runs the extraction from scratch via gl.eq_principle.strict_eq -- no hand-written validator that could shallowly check shape instead of truly re-deriving the answer. Deterministic type-specific normalization (decimal formatting, strict ISO-8601, canonical true/false) is what makes byte-for-byte consensus across independent model runs achievable in practice. Output is a rigid three-field schema -- value, type, sources_used -- retrievable standalone via get_canonical(). No confidence scores or free text that could drift. No state written unless every URL is fetched. Hardened by self-audit against a verified numeric DoS and adversarial JSON parsing. 44 direct-mode tests pass, genvm-lint clean.
```

## Deployed contract

- **Network:** GenLayer Testnet Bradbury
- **Address (v1.1.0, final):** `0xa521FF6962c79c24e23003614C12b83652847350`
- **Deploy transaction:** `0xe7dc15bade14d4482e368ba486ebba1e0e960e87b8cd17da54a3666e3a7a421f` (`FINALIZED` / `AGREE` / `FINISHED_WITH_RETURN`)
- **Explorer:** https://explorer-bradbury.genlayer.com/address/0xa521FF6962c79c24e23003614C12b83652847350
- **Post-deploy read verified:** `get_extraction_count()` returned `0`, `list_extraction_ids()` returned `[]`, both immediately after deploy.
- **Live write verification:** `extract()` call against the Wikipedia Gold article, instruction "the atomic number of gold", `expected_type="number"` — tx `0x5c1da48c2959bcbc5a8f9e40c349e1e172c742fc621600d3f164a0ab913fb777`, confirmed `FINALIZED`/`AGREE`/`FINISHED_WITH_RETURN`, 3 AGREE / 2 TIMEOUT (clean majority). Read back afterward: `list_extraction_ids()` → `["extraction-0"]`; `get_extraction("extraction-0")` → correct full record with canonical value `"79"`.

**Superseded prior deployments (do not use):**
- `0x22c29f2FBBA586a444DaA3Cf6Bc11E2903Aaf94b` (hardened, pre-`list_extraction_ids`), deploy tx `0x8d2194cbf14960b316a0c68040ea66f6a4b187b2ae338661198bb256637dbfbd` (ACCEPTED/AGREE). Live end-to-end write independently confirmed correct via trace (`result_code: 0`, canonical value `"79"`) even though consensus-status finalization was slow.
- `0xEfD0e49c37a3eC544E669869515197155c0bA1Bb` (pre-hardening), deploy tx `0x2581ee455799cd1c05041e91be8d7f3b818bc54694980e1cea1c8c1808572e41` (FINALIZED/AGREE). Its own live verification finalized with a 5 AGREE / 6 TIMEOUT deciding-round split across 11 validators — see `docs/DESIGN.md` §9 for the full, honest account.

## Repository

https://github.com/Fortune9thx/independent-canonical-extractor

## Key features

- Independent re-execution consensus via `gl.eq_principle.strict_eq` — every validator re-fetches every evidence URL and re-runs the extraction from scratch; no shape-only validator exists to get wrong.
- Rigid, sortable three-field canonical schema (`value`, `type`, `sources_used`) — no confidence scores, percentages, or free text anywhere in the compared/stored output — directly retrievable unwrapped via `get_canonical()`.
- Deterministic, type-specific normalization (number/date/boolean/short_string) is the mechanism that makes strict byte-for-byte consensus achievable across genuinely independent model runs, not just theoretically correct.
- No state write unless every required evidence URL was successfully fetched by every agreeing node.
- `TreeMap[str, str]`-only storage — a choice actively re-examined (not just inherited) against three comparable accepted submissions that use typed `TreeMap[str, DataclassType]` storage, and deliberately kept: see `docs/DESIGN.md` §5.
- `list_extraction_ids()` lets any caller enumerate every extraction ever recorded, no prior knowledge of an instruction string required.
- Hardened by a hostile self-audit: a verified numeric-normalization DoS (a tiny attacker-supplied string could otherwise force a validator-crashing million-character output) was found and fixed, along with a fragile JSON-extraction heuristic and a case-sensitivity gap in URL deduplication — see `docs/WHY_THIS_PASSES_REVIEW.md` for all findings and their fixes.
- 44 passing direct-mode tests, `genvm-lint check` and `genvm-lint validate` both clean, CI running all three on every push (verified green on a real GitHub Actions run, not just present).

## Evidence of quality

```
$ genvm-lint check contracts/IndependentCanonicalExtractor.py
✓ Lint passed (3 checks)
✓ Validation passed
  Contract: IndependentCanonicalExtractor
  Methods: 6 (5 view, 1 write)

$ gltest tests/direct/test_independent_canonical_extractor.py -v
============================= 44 passed in 5.93s ==============================
```

## Links

- README: see repository root
- Design rationale: `docs/DESIGN.md`
- Rejection-pattern mapping: `docs/WHY_THIS_PASSES_REVIEW.md`
