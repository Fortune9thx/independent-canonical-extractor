# IndependentCanonicalExtractor

A reusable [GenLayer](https://genlayer.com) Intelligent Contract primitive that extracts a single, rigidly normalized canonical value from live web evidence, under full independent re-execution by every validator in consensus.

**Deployed on Testnet Bradbury (v1.1.0, final):** [`0xa521FF6962c79c24e23003614C12b83652847350`](https://explorer-bradbury.genlayer.com/address/0xa521FF6962c79c24e23003614C12b83652847350) — deploy tx [`0xe7dc15ba...a7a421f`](https://explorer-bradbury.genlayer.com/tx/0xe7dc15bade14d4482e368ba486ebba1e0e960e87b8cd17da54a3666e3a7a421f), confirmed `FINALIZED`/`AGREE`/`FINISHED_WITH_RETURN`. Live end-to-end write also confirmed `FINALIZED` — tx [`0x5c1da48c...913fb777`](https://explorer-bradbury.genlayer.com/tx/0x5c1da48c2959bcbc5a8f9e40c349e1e172c742fc621600d3f164a0ab913fb777), evidence: the Wikipedia Gold article, instruction: "the atomic number of gold", correctly returning canonical value `"79"`, with `list_extraction_ids()` and `get_extraction()` both read back correctly afterward. This build includes the full security-hardening pass and the comparative-review additions (`list_extraction_ids`) — see [docs/WHY_THIS_PASSES_REVIEW.md](docs/WHY_THIS_PASSES_REVIEW.md#self-audit-findings-fixed-before-submission). Two earlier addresses (`0xEfD0e49c37a3eC544E669869515197155c0bA1Bb`, `0x22c29f2FBBA586a444DaA3Cf6Bc11E2903Aaf94b`) are both superseded — do not use them. See [docs/DESIGN.md §9](docs/DESIGN.md#9-live-network-observation-round-timeout-vs-real-fetchllm-latency) for a full, honest account of the first deployment's live-verification transaction, including an observed round that settled via a validator-timeout split rather than clean unanimous agreement.

## The trust problem

Any smart contract that wants to pull a fact from the outside world — a price, a date, a yes/no outcome, a short answer — into on-chain state faces the same problem: whoever reports that fact could lie, or a plain oracle could report something no one can independently check. GenLayer's Intelligent Contracts solve this differently from a traditional oracle: instead of one party reporting a value that the chain accepts on trust, **every validator that votes AGREE has independently re-derived the answer from scratch** — reading the installed SDK's own `eq_principle.py` confirms `strict_eq`'s validator literally re-executes the entire leader function, evidence fetch included, and only agrees on exact byte-for-byte equality with its own independently-produced result. No validator can free-ride on another's claim; that is the actual, structural guarantee this contract provides.

What this does **not** guarantee is that a large share of the total validator set necessarily completes that re-derivation before a round finalizes — how many validators respond in time is governed by GenLayer's own consensus protocol (rotations and round timeouts), not by this contract, and is a liveness/timing property distinct from the integrity property above. The real, live transaction referenced below finalized with only 5 of 11 validators completing full independent verification in time; the other 6 timed out rather than disagreeing. That's reported honestly here and in [docs/DESIGN.md](docs/DESIGN.md#9-live-network-observation-round-timeout-vs-real-fetchllm-latency) rather than glossed over, because the distinction matters: every vote that *did* land was a genuine, independent re-derivation — nothing was ever accepted on trust.

That guarantee is easy to state and easy to build wrong. The two most common failure modes — both real reasons GenLayer Portal reviewers have rejected past submissions — are:

1. A validator that only checks the *shape* of the leader's claimed answer (is it valid JSON? is it in range?) instead of re-deriving it from the evidence itself.
2. A quantitative outcome (a score, a confidence percentage) that is not exactly what consensus agreed on, so two honest, independent extractions can differ slightly and either fail consensus constantly or force a "close enough" comparator that reopens the same trust gap.

`IndependentCanonicalExtractor` is built specifically so neither failure mode is structurally possible. See [docs/WHY_THIS_PASSES_REVIEW.md](docs/WHY_THIS_PASSES_REVIEW.md) for the full mapping against known rejection patterns.

## What it does

A caller submits:

- `evidence_urls` — 1 to 3 URLs the extraction must be grounded in
- `extraction_instruction` — a plain-language description of the one fact to extract (e.g. *"the closing price of GLT on 2024-01-15"*)
- `expected_type` — `"number"`, `"date"`, `"boolean"`, or `"short_string"`

Every node in the validator set — leader and every validator, completely independently — fetches every evidence URL fresh and runs the same extraction from scratch. Each node's raw model answer is passed through a deterministic, type-specific normalization step (strip currency symbols and trailing zeros from numbers, force dates to strict `YYYY-MM-DD`, collapse boolean synonyms to `"true"`/`"false"`, trim whitespace from short strings) before being compared — any value that can't be normalized safely, or is out of a sane bound (see the DoS-hardening note in `docs/DESIGN.md`), is rejected outright rather than silently coerced. Only when every independently-normalized answer is **byte-for-byte identical** does the round reach consensus and get written to storage.

## How consensus actually works here

```mermaid
sequenceDiagram
    participant Caller
    participant Leader
    participant Validators as Every Validator (independently)
    participant Chain

    Caller->>Leader: extract(evidence_urls, instruction, expected_type)
    Leader->>Leader: fetch every evidence_url (gl.nondet.web.render)
    Leader->>Leader: exec_prompt(instruction + evidence)
    Leader->>Leader: normalize raw answer -> {value, type, sources_used}
    Leader-->>Chain: propose canonical_json (sort_keys=True)

    Chain->>Validators: re-run the SAME leader_fn, independently
    Validators->>Validators: own fetch of every evidence_url
    Validators->>Validators: own exec_prompt call
    Validators->>Validators: own normalize step
    Validators-->>Chain: AGREE only if own canonical_json == leader's, byte-for-byte

    alt enough validators AGREE within the round window
        Chain->>Chain: write extractions[id] + instruction_to_latest[instr]
        Chain-->>Caller: extraction_id
    else any required fetch failed, or agreement wasn't reached
        Chain-->>Caller: revert -- no state written
    end
```

This is not a simplification for the diagram — it is exactly what `gl.eq_principle.strict_eq(leader_fn)` does. Reading the installed SDK's own `eq_principle.py` confirms `strict_eq`'s validator is `gl.vm.spawn_sandbox(leader_fn)` followed by an exact equality check against the leader's result. There is no custom, hand-written validator in this contract that could be built wrong — the re-execution guarantee comes from the SDK primitive itself.

## Canonical output schema

Every extraction agrees on, and stores, exactly this object (and nothing else):

| Field | Type | Description |
|---|---|---|
| `value` | string | The extracted value, always carried as a normalized string regardless of `type` (keeps the payload calldata-safe and avoids any float-encoding issue) |
| `type` | `"number"` \| `"date"` \| `"boolean"` \| `"short_string"` | Echoed from the caller's `expected_type` — never model-derived |
| `sources_used` | integer | Always equal to `len(evidence_urls)`, since no state is written unless every URL was fetched successfully |

Serialized with `json.dumps(..., sort_keys=True)` before it crosses the Equivalence Principle boundary or is written to storage. No confidence score, percentage, partial credit, or free-text reasoning field exists anywhere in this object, by design — see [docs/DESIGN.md](docs/DESIGN.md).

## Contract interface

| Method | Kind | Description |
|---|---|---|
| `extract(evidence_urls: list[str], extraction_instruction: str, expected_type: str = "number") -> str` | write | Fetches evidence, extracts and normalizes the canonical value under independent re-execution consensus, persists it, returns the new `extraction_id` |
| `get_extraction(extraction_id: str) -> str` | view | Full JSON-encoded extraction record (instruction, evidence URLs, canonical `{value, type, sources_used}`, submitter, timestamp) |
| `get_canonical(extraction_id: str) -> str` | view | Just the bare `{value, type, sources_used}` object, `sort_keys=True`, byte-identical to what every validator actually compared under `strict_eq` — no wrapper |
| `get_latest_for_instruction(instruction: str) -> str` | view | The `extraction_id` of the most recent extraction for an exact instruction string |
| `get_extraction_count() -> u256` | view | Total number of extractions ever recorded |
| `list_extraction_ids() -> DynArray[str]` | view | Every `extraction_id` ever created, oldest first — lets a caller enumerate all extractions without already knowing an instruction string |

## Integration example

Integration is two separate steps, deliberately not one round-trip call — `extract` is a **write** method and must be submitted as its own top-level transaction (by whoever wants an extraction to exist), while reading a result back is a cheap **view** call any contract or client can make at any time afterward.

**Step 1 — submit the extraction as your own transaction** (from an off-chain caller, e.g. the GenLayer CLI):

```bash
genlayer write <deployed_address> extract \
  --args '["https://example.com/market-report"]' "the closing price of GLT on 2024-01-15" "number"
```

**Step 2 — any contract (or off-chain client) reads the agreed result via a view call**, once that transaction has finalized:

```python
# Inside another Intelligent Contract, cross-contract reads use
# gl.get_contract_at(...).view() -- view calls only, since a
# cross-contract WRITE has known limitations on the current Bradbury
# build (see examples/consumer_example.py for a full working contract
# using exactly this pattern).
extractor = gl.get_contract_at(Address("<deployed_address>"))
record = json.loads(extractor.view().get_extraction(extraction_id))
price = record["canonical"]["value"]  # e.g. "42.5" -- always a string
```

Never call `extract` itself through a cross-contract `.view()`/write proxy — it must be the caller's own direct transaction, exactly as shown in Step 1.

## Why GenLayer is required

A traditional oracle contract has no way to make "the model looked at real evidence and reasoned about it" a property the chain itself can verify — it can only check a signature. GenLayer's validator set running the exact same non-deterministic extraction independently, with consensus gated on exact agreement of a rigidly normalized output, is what turns "trust the reporter" into "trust that every party whose vote counted independently arrived at the identical answer, with no vote ever accepted on the strength of another's claim." That is only possible on a chain with native, protocol-level support for non-deterministic execution and the Equivalence Principle — see [docs/DESIGN.md](docs/DESIGN.md) for the full architecture rationale, including an honest account of what this guarantee does and doesn't cover.

## Repository layout

```
contracts/IndependentCanonicalExtractor.py   the contract
tests/direct/                                gltest direct-mode test suite (43 tests)
docs/DESIGN.md                               deep design rationale, threat model, integration guide
docs/WHY_THIS_PASSES_REVIEW.md               mapping against known Portal rejection patterns
examples/consumer_example.py                 a mock consumer contract reading extractions
PORTAL_SUBMISSION.md                         submission text for the GenLayer Portal
FINAL_CHECKLIST.md                           pre-submission verification checklist
.github/workflows/ci.yml                     genvm-lint + gltest run on every push
```

## Testing

```bash
pip install genlayer-test genvm-linter Pillow
genvm-lint check contracts/IndependentCanonicalExtractor.py
gltest tests/direct/test_independent_canonical_extractor.py -v
```

44 direct-mode tests covering every `expected_type` happy path, deterministic-normalization convergence (different raw model phrasing producing the identical canonical value), the full input-validation surface, the "no state write unless every evidence URL was fetched and the answer normalized cleanly" invariant, and a dedicated hardening suite: the verified Decimal-exponent DoS attack rejected both as a unit test and end-to-end through `extract()`, the balanced-brace JSON scanner against adversarial model output, `get_canonical`'s literal-schema fidelity, and case-insensitive URL deduplication without conflating case-sensitive paths. `genvm-lint check` passes with zero warnings. See [docs/WHY_THIS_PASSES_REVIEW.md](docs/WHY_THIS_PASSES_REVIEW.md#self-audit-findings-fixed-before-submission) for what a hostile self-review found and how each finding was closed.

## License

[MIT](LICENSE)
