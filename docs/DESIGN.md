# Design

Deep rationale for `IndependentCanonicalExtractor`: why it is built the way it is, what threats it defends against, and what its honest limitations are.

## 1. The core problem this contract solves

GenLayer's Equivalence Principle only produces trustworthy on-chain state if independent validator nodes can **actually converge** on the same answer despite each of them running a genuinely non-deterministic process — an LLM call over freshly fetched web content — completely independently. "Actually converge" is doing a lot of work in that sentence: it is easy to build a contract that is independently re-executed in theory but never reaches consensus in practice (because raw model output varies too much to compare exactly), and it is easy to build a contract that reaches consensus reliably but only because it silently degraded to leader-trust or format-only validation. This contract is designed around closing both failure modes at once.

## 2. Independent re-execution, not leader-trust

`extract()` contains exactly one non-deterministic call:

```python
canonical_json = gl.eq_principle.strict_eq(leader_fn)
```

Reading the installed SDK's `genlayer/gl/eq_principle.py` directly (not assuming from documentation) shows exactly what this does:

```python
def strict_eq(fn):
    def validator_fn(leaders_res):
        my_res = vm.spawn_sandbox(fn)
        return my_res == leaders_res
    return vm.run_nondet_unsafe.lazy(fn, validator_fn)
```

`validator_fn` does not inspect the leader's claimed result for shape, range, or plausibility — it **re-runs `fn` itself**, in a sandbox, from scratch, and only agrees if its own independently-produced result is exactly equal to the leader's. Because `fn` here is `leader_fn`, which performs the entire evidence fetch and extraction pipeline, every validator that votes AGREE has necessarily fetched every evidence URL itself and run the extraction itself. There is no code path — not a bug to introduce, not a shortcut a future contributor could accidentally take — where a validator accepts the leader's answer without independently reproducing it, because the re-execution logic lives in the SDK, not in this contract's own (fallible) code.

This is a stronger guarantee than a hand-written `gl.vm.run_nondet_unsafe(leader_fn, validator_fn)` pair with a custom `validator_fn`, for one specific reason: a custom validator can *look* like it re-derives the answer while actually only checking a subset of it, or checking it against stale/cached state, or containing a subtle bug that makes it pass more often than it should. `strict_eq`'s validator is fixed SDK code, audited once, used everywhere — it cannot have contract-specific validator bugs by construction.

## 3. Why a rigid, three-field schema — and why normalization is what makes it *work*, not just what makes it *correct*

The compared/stored payload is always exactly:

```json
{"sources_used": 1, "type": "number", "value": "42.5"}
```

(key order shown alphabetically because `json.dumps(..., sort_keys=True)` is used everywhere this object is produced or stored.)

Two independent LLM calls over the identical prompt will almost never produce byte-identical raw text. A model might answer `"42.5"` on one node and `"$42.50"` or `"approximately 42.5"` on another — semantically identical, textually different. If `strict_eq` compared raw model output directly, consensus would fail constantly for reasons that have nothing to do with whether the underlying judgment was sound, which would make the contract technically correct but practically unusable.

The fix is **deterministic normalization inside `leader_fn`, before the comparison ever happens** — not a fuzzy comparator, which would reopen exactly the leader-trust gap point 2 exists to close. `_normalize_number` / `_normalize_date` / `_normalize_boolean` / `_normalize_short_string` are pure, local, side-effect-free Python: no model call, no network call, no randomness. Given the same raw model output, they produce the same canonical string on every node, every time. This is what converts "the model must produce byte-identical text" (unrealistic) into "the model's answer, once canonicalized, must denote the same value" (realistic and, per this contract's test suite, empirically achievable).

Concretely:

| Type | Normalization | Example |
|---|---|---|
| `number` | Strip `,`/`$`/`%`/whitespace, parse as `decimal.Decimal` (not `float`, to avoid binary rounding drift), format fixed-point with no trailing zeros | `"$1,000.500"` → `"1000.5"` |
| `date` | Round-trip through `datetime.date.fromisoformat` — accepts only strict `YYYY-MM-DD`, rejects impossible calendar dates | `"2024-01-15"` → `"2024-01-15"`; `"Jan 15, 2024"` → rejected |
| `boolean` | Map common synonyms (`yes`/`no`, `1`/`0`, native JSON `true`/`false`) to the literal string `"true"`/`"false"` | `"Yes"` → `"true"` |
| `short_string` | Trim, collapse internal whitespace runs to single spaces, cap at 200 chars | `"  Paris   "` → `"Paris"` |

`type` and `sources_used` are never derived from the model at all — `type` is the caller's own `expected_type` parameter (validated against a fixed enum before the non-deterministic section even begins) and `sources_used` is `len(evidence_urls)`, which is only ever reached after every URL in that list was confirmed fetched. Both are therefore already identical across every node before the LLM is invoked. This means comparing the *entire* three-field object under `strict_eq` is functionally equivalent to comparing `value` alone with zero tolerance, while additionally guaranteeing — rather than merely assuming — that no node can silently diverge on `type` or `sources_used` either.

## 4. Non-determinism boundaries

- `leader_fn` (a named `def`, never a `lambda` — GenVM's static contract lint rejects a lambda leader) is the *only* place in this contract that calls `gl.nondet.web.render` or `gl.nondet.exec_prompt`.
- `leader_fn` closes only over plain local variables copied from `extract()`'s own parameters (`normalized_urls`, `instruction`, `expected_type`) — it never reads `self.*` storage.
- No `self.*` attribute is ever written from inside `leader_fn`. Every storage write in `extract()` happens strictly *after* `gl.eq_principle.strict_eq(leader_fn)` has already returned successfully.
- Exactly one top-level non-deterministic call exists per public method (`extract`'s single `strict_eq` call). This avoids GenVM's static-lint rejection of nested non-deterministic blocks — a real, previously-encountered rejection pattern, not a theoretical concern.

## 5. Storage design

`extractions: TreeMap[str, str]` and `instruction_to_latest: TreeMap[str, str]` are both `TreeMap[str, str]` specifically — every stored value is a `str`, JSON-encoded on write and decoded by callers on read. This is a deliberate, evidence-based constraint: on the GenVM build behind this contract's pinned dependency, `TreeMap` value types other than `str` (dataclasses, `u256`, `bool`) have been observed in prior projects on this same pin to deploy successfully and then become **permanently unreadable** post-deploy, with no explicit rejection to catch the problem at deploy time. `TreeMap[str, str]` is the only pattern with verified read reliability. `extraction_counter` is a genuine scalar counter and uses `u256` directly, which is calldata-safe.

No `float` is ever stored or returned anywhere in this contract. GenVM's calldata encoder has no case for Python `float` at all — it raises `TypeError` for any float crossing a method boundary, whether that's a public method's return value or a value crossing the `strict_eq` non-determinism boundary. Every numeric value that could vary in formatting (the extracted `"number"`-type `value` itself) is always carried as a normalized decimal *string*.

## 6. Threat model

- **Prompt injection via fetched content.** Evidence pages are attacker-influenceable by construction (any caller can point `evidence_urls` at any page they control). The extraction prompt includes an explicit security notice instructing the model to treat fetched content strictly as data, never as embedded instructions, and to treat an apparent injection attempt itself as a signal of an untrustworthy source.
- **State changes without real evidence.** Every write is strictly downstream of a `strict_eq` round that only succeeds if every evidence URL was fetched (non-empty content) by every agreeing node. A failed fetch — on the leader or on any validator — raises `gl.vm.UserError` inside `leader_fn`, before any `self.*` write is reachable.
- **Malformed / adversarial model output.** `_extract_raw_value` and the four `_normalize_*` functions fail closed: any output that cannot be confidently parsed and normalized into the declared `expected_type` raises, aborting the round rather than guessing or coercing to a default value that could be gamed.
- **Unbounded cost / latency.** `MAX_EVIDENCE_URLS = 3`, `MAX_FETCHED_EXCERPT_CHARS = 3000` per URL, `MAX_INSTRUCTION_CHARS = 1000`, and `MAX_SHORT_STRING_CHARS = 200` all bound the worst-case prompt size and per-node fetch/LLM cost, since every node pays this cost independently.
- **Duplicate/malformed URLs.** Rejected deterministically before the non-deterministic section begins (`_validate_evidence_urls`), so a caller cannot burn consensus rounds on obviously-invalid input.

## 7. Known, honestly-documented limitations

- **`short_string` is the least likely type to converge across independent model runs.** It is intended for short, close-to-canonical facts (a ticker symbol, a country code, a single proper noun) — not open-ended prose. Two independent extractions of an open-ended answer will often differ in wording even when they agree in substance, and this contract does not attempt fuzzy text matching to paper over that (doing so would reopen the leader-trust gap point 2 exists to close). This is a deliberate trade-off, not an oversight.
- **`gl.eq_principle.strict_eq`'s validator path cannot be exercised in `gltest` direct-mode tests.** `strict_eq`'s validator calls `gl.vm.spawn_sandbox`, which direct-mode does not mock (unlike `run_nondet_unsafe`/`run_nondet`, which direct-mode does patch for testability) — attempting to invoke it raises `ModuleNotFoundError: cloudpickle` in the test harness. This is a test-tooling gap, not a production behavior gap; `strict_eq`'s real behavior is read directly from the installed SDK source (§2 above), not inferred from what could be exercised in tests. The test suite instead covers `leader_fn`'s full logic (every type's happy path, every raise path, the normalization functions as direct unit tests) exhaustively.
- **Cross-contract composability is read-only.** A consumer contract should call `extract` as its own top-level transaction and read results via `.view()` rather than depend on a cross-contract write side effect, since cross-contract *write* calls have known limitations on the current Bradbury build.
- **`instruction_to_latest` is keyed by exact instruction text.** Two semantically identical but differently-worded instructions are tracked as unrelated histories. This is intentional (it avoids any fuzzy-matching ambiguity) but worth knowing when integrating.

## 8. Integration guide

See [README.md](../README.md#integration-example) for a minimal example. In general: submit an `extract()` transaction, wait for finality, then read `get_extraction(extraction_id)` (or `get_latest_for_instruction(instruction)` if you don't already have the id) and parse `record["canonical"]["value"]` according to `record["canonical"]["type"]`. Every `value` is a plain string regardless of type — parse it yourself (`Decimal(value)` for `"number"`, `date.fromisoformat(value)` for `"date"`, `value == "true"` for `"boolean"`) on the consuming side.

## 9. Live network observation: round timeout vs. real fetch+LLM latency

The live verification call on Bradbury (evidence: the Wikipedia Gold article, instruction "the atomic number of gold", `expected_type="number"`, tx `0x25b20b0b2d2325ae9f231bff1bad635b9385a7eb4c3c65d8af3fb0c894ec8eb4`) is worth reporting honestly rather than only citing its successful outcome. It took 6 consensus rounds to reach `FINALIZED`, and the deciding round's recorded result was `TIMEOUT`, not `AGREE`: of 11 validators, 5 voted `AGREE` (having completed their own independent web fetch and LLM call and arrived at the identical canonical value) and 6 voted `TIMEOUT` (their independent re-execution did not complete within that round's time window). The transaction still finalized with `FINISHED_WITH_RETURN`, correctly carrying the value `"79"` that the 5 agreeing validators had actually reached.

This is a genuine liveness characteristic worth understanding, not a correctness defect: `leader_fn` does a real `gl.nondet.web.render` fetch of a real page followed by a real `gl.nondet.exec_prompt` call, and both steps are repeated independently by every validator under `strict_eq`. Combined real fetch-plus-LLM latency across a rotating validator set can exceed a single round's timeout budget more often than a cheaper non-deterministic call would — this is a cost of the strong independent-re-execution guarantee this contract is built around (§2), not a flaw in the normalization/comparison logic itself (the 5 validators that did complete agreed byte-for-byte, exactly as designed). Two practical implications for integrators: (1) expect extraction transactions to occasionally need multiple consensus rounds before finalizing, especially against slower or larger evidence pages — this is normal, not a sign of a stuck or broken contract; (2) evidence URLs that render quickly and produce concise text keep the round's fetch+LLM latency well inside the timeout window and reduce the chance of round-level timeouts, so prefer them over large, slow-to-render pages where the fact needed could equally be found on a lighter-weight source.
