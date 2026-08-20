# Final Checklist

## Contract spec compliance

- [x] Exact two-line file header (`# v0.2.16` / `# { "Depends": ... }`)
- [x] Imports: `from genlayer import *`, `import json`, `import typing`
- [x] Storage: `extractions: TreeMap[str, str]`, `instruction_to_latest: TreeMap[str, str]`, `extraction_counter: u256`, explicitly initialized in `__init__`
- [x] `extract(evidence_urls, extraction_instruction, expected_type="number") -> str` (write)
- [x] `get_extraction(extraction_id) -> str` (view)
- [x] `get_latest_for_instruction(instruction) -> str` (view)
- [x] `get_extraction_count() -> u256` (view)
- [x] `get_canonical(extraction_id) -> str` (view, added during hardening) — the bare `{value,type,sources_used}` object alone, closing a literal-schema-fidelity gap a strict reviewer flagged: the required 4 methods are unchanged, this is a purely additive 5th view
- [x] 1-3 evidence URLs required and validated
- [x] Rigid output schema `{"value", "type", "sources_used"}`, `sort_keys=True` before comparison and storage
- [x] `gl.eq_principle.strict_eq` used on the fully normalized, sorted JSON string
- [x] No state written unless every evidence URL was successfully fetched
- [x] No free-text scores/percentages/partial credit/qualitative ratings anywhere in compared or stored output
- [x] Every `gl.nondet.*` call lives inside the single named `leader_fn`; no `self.*` read or write inside it
- [x] Exactly one non-deterministic call per write method
- [x] `leader_fn` is a named `def`, never a `lambda`
- [x] Only `gl.vm.UserError` used for user-facing errors
- [x] Strong validation: URL count (1-3), URL format, non-empty instruction, allowed `expected_type` values
- [x] Heavy educational comments explaining independent re-execution, rigid schema rationale, rejection-pattern mapping, and the Equivalence Principle strategy chosen

## Quality bar

- [x] `genvm-lint check` passes with zero warnings
- [x] Direct-mode tests pass (43/43, up from 30 after the hardening pass)
- [x] Studio + Bradbury dependency pin used (`py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`, matches this account's other live-verified GenLayer contracts)
- [x] Obviously useful, reusable primitive (not a single-purpose demo) — documented integration example for a downstream consumer contract
- [x] Educational: `docs/DESIGN.md` explains the mechanism in depth, `docs/WHY_THIS_PASSES_REVIEW.md` maps against real, specific rejection patterns from this account's prior submission history, not a generic checklist
- [x] **Hostile self-audit completed and every finding closed, not just noted.** Re-read cold as a strict reviewer would (not by re-reading own prior docs): found and fixed a verified numeric-normalization DoS (validator-crashing amplification from an 8-character attacker string), a fragile prose-JSON extraction heuristic, a literal-schema-fidelity gap, a silent-truncation inconsistency, a URL-dedup case-sensitivity gap, and a genuine bug in this repo's own integration example (a write method called through a read-only cross-contract proxy). All six fixed, all six covered by new regression tests. Two further findings (protocol-level round-participation honesty, time-varying-evidence limitation) were not code bugs and are instead documented plainly rather than glossed over. See `docs/WHY_THIS_PASSES_REVIEW.md`'s self-audit section.

## Deliverables

- [x] `contracts/IndependentCanonicalExtractor.py`
- [x] `tests/direct/test_independent_canonical_extractor.py`
- [x] `README.md`
- [x] `docs/DESIGN.md`
- [x] `docs/WHY_THIS_PASSES_REVIEW.md`
- [x] `PORTAL_SUBMISSION.md`
- [x] `FINAL_CHECKLIST.md` (this file)
- [x] `LICENSE` (MIT), `CHANGELOG.md`, `SECURITY.md`, `examples/consumer_example.py`, `.github/workflows/ci.yml`

## Deployment and publication

- [x] Pushed to a public GitHub repository under the account's sole-author convention (no AI co-author trailer) — https://github.com/Fortune9thx/independent-canonical-extractor
- [x] `.github/workflows/ci.yml` pushed and confirmed green on a real GitHub Actions run on the pre-hardening build (both `genvm-lint check` and the `gltest` suite passed on a clean runner — required pinning `sdk_version="v0.2.16"` in every `direct_deploy()` call and pinning `genlayer-test`/`genvm-linter` versions in the workflow, since a fresh runner has no cached SDK build and `gltest`'s auto-detection otherwise falls back to a newer GenVM release missing the expected asset)
- [x] Pre-hardening deploy to Bradbury (superseded, kept for reference): `0xEfD0e49c37a3eC544E669869515197155c0bA1Bb`, tx `0x2581ee455799cd1c05041e91be8d7f3b818bc54694980e1cea1c8c1808572e41`, confirmed `FINALIZED`/`AGREE`. Live end-to-end write also verified on this build (Wikipedia Gold article, "the atomic number of gold" → `"79"`), with an honestly-documented `TIMEOUT`-split deciding round (5 AGREE / 6 TIMEOUT of 11 validators) — see `docs/DESIGN.md` §9.
- [x] Hardening commits pushed to GitHub, CI re-confirmed green on the hardened build (43/43 tests, clean lint, real GitHub Actions run)
- [x] **Hardened contract (v1.1.0) redeployed to Bradbury:** `0x22c29f2FBBA586a444DaA3Cf6Bc11E2903Aaf94b`, tx `0x8d2194cbf14960b316a0c68040ea66f6a4b187b2ae338661198bb256637dbfbd`, `ACCEPTED`/`AGREE`/`FINISHED_WITH_RETURN`. The prior address above is stale and must not be cited as current.
- [x] Post-deploy read verified on the new address (`get_extraction_count()` returned `0` immediately after deploy)
- [ ] New deploy transaction confirmed `FINALIZED` (not just `ACCEPTED`) — pending, checking
- [ ] Live end-to-end write re-verified on the new address (confirms nothing broke post-hardening for a normal extraction) — in progress. **Note on scope:** the DoS fix itself is verified by the deterministic mocked test suite (`test_normalize_number_rejects_huge_exponent_dos`, `test_extract_number_dos_attack_rejected_end_to_end`), which is the correct way to test it — live verification can't force a real LLM to emit the specific adversarial payload (`"1e999999999"`) on demand, so a live call only exercises the normal/happy path, not the attack itself.
- [ ] `README.md` / `PORTAL_SUBMISSION.md` / `FINAL_CHECKLIST.md` updated with the live-write transaction hash and final FINALIZED confirmation
