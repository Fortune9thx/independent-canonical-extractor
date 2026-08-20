"""Direct-mode tests for IndependentCanonicalExtractor.

Covers: happy paths for every expected_type, deterministic normalization
behavior (the mechanism that makes independent-re-execution consensus
achievable in practice), input validation, and the "no state write unless
every evidence URL was successfully fetched and the model's answer
normalized cleanly" invariant.
"""

import json
import sys

import pytest

CONTRACT_PATH = "contracts/IndependentCanonicalExtractor.py"


def _module():
    """Returns the already-loaded contract module so pure, side-effect-free
    module-level helpers (_normalize_number, _normalize_date, ...) can be
    unit-tested directly, without going through a contract method call."""
    return sys.modules["_contract_IndependentCanonicalExtractor"]


# ---------------------------------------------------------------------------
# Happy paths, one per expected_type
# ---------------------------------------------------------------------------


def test_extract_number_happy_path(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/price"
    direct_vm.mock_web(url, {"status": 200, "body": "GLT closed at $42.50 today."})
    direct_vm.mock_llm(r".", '{"value": "$42.50"}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="the closing price of GLT",
        expected_type="number",
    )
    assert extraction_id == "extraction-0"

    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"] == {
        "value": "42.5",
        "type": "number",
        "sources_used": 1,
    }
    assert record["instruction"] == "the closing price of GLT"
    assert record["evidence_urls"] == [url]
    assert record["expected_type"] == "number"


def test_extract_date_happy_path(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/launch"
    direct_vm.mock_web(url, {"status": 200, "body": "The launch happened on 2024-01-15."})
    direct_vm.mock_llm(r".", '{"value": "2024-01-15"}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="the launch date",
        expected_type="date",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"] == {
        "value": "2024-01-15",
        "type": "date",
        "sources_used": 1,
    }


def test_extract_boolean_happy_path(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/status"
    direct_vm.mock_web(url, {"status": 200, "body": "The mission was a success."})
    direct_vm.mock_llm(r".", '{"value": "yes"}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="whether the mission succeeded",
        expected_type="boolean",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"] == {
        "value": "true",
        "type": "boolean",
        "sources_used": 1,
    }


def test_extract_short_string_happy_path(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/city"
    direct_vm.mock_web(url, {"status": 200, "body": "The event was hosted in   Paris   ."})
    direct_vm.mock_llm(r".", '{"value": "  Paris  "}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="the host city",
        expected_type="short_string",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"] == {
        "value": "Paris",
        "type": "short_string",
        "sources_used": 1,
    }


# ---------------------------------------------------------------------------
# Normalization convergence: different raw model phrasing -> same canonical
# value. This is the mechanism that makes strict_eq's byte-for-byte
# consensus achievable across independently-run nodes in practice.
# ---------------------------------------------------------------------------


def test_number_normalization_strips_formatting(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/pop"
    direct_vm.mock_web(url, {"status": 200, "body": "Population: 1,000,000"})
    direct_vm.mock_llm(r".", '{"value": "1,000,000.00"}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="the population",
        expected_type="number",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"]["value"] == "1000000"


def test_number_normalization_negative_and_fraction(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/temp"
    direct_vm.mock_web(url, {"status": 200, "body": "The temperature dropped to -3.250 degrees."})
    direct_vm.mock_llm(r".", '{"value": "-3.250"}')

    extraction_id = contract.extract(
        evidence_urls=[url],
        extraction_instruction="the temperature",
        expected_type="number",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"]["value"] == "-3.25"


def test_boolean_normalization_variants_agree(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/status"
    direct_vm.mock_web(url, {"status": 200, "body": "Confirmed: it shipped."})

    for raw in ('{"value": "true"}', '{"value": "1"}', '{"value": true}'):
        direct_vm.clear_mocks()
        direct_vm.mock_web(url, {"status": 200, "body": "Confirmed: it shipped."})
        direct_vm.mock_llm(r".", raw)
        extraction_id = contract.extract(
            evidence_urls=[url],
            extraction_instruction="whether it shipped",
            expected_type="boolean",
        )
        record = json.loads(contract.get_extraction(extraction_id))
        assert record["canonical"]["value"] == "true"


# ---------------------------------------------------------------------------
# Bookkeeping: extraction_id sequence, counter, latest-for-instruction index
# ---------------------------------------------------------------------------


def test_extraction_counter_and_id_sequence(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Answer is 1."})
    direct_vm.mock_llm(r".", '{"value": "1"}')

    assert contract.get_extraction_count() == 0
    first_id = contract.extract(
        evidence_urls=[url], extraction_instruction="first fact", expected_type="number"
    )
    second_id = contract.extract(
        evidence_urls=[url], extraction_instruction="second fact", expected_type="number"
    )
    assert first_id == "extraction-0"
    assert second_id == "extraction-1"
    assert contract.get_extraction_count() == 2


def test_get_latest_for_instruction(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Answer is 1, then 2."})

    direct_vm.mock_llm(r".", '{"value": "1"}')
    contract.extract(
        evidence_urls=[url], extraction_instruction="the answer", expected_type="number"
    )
    direct_vm.clear_mocks()
    direct_vm.mock_web(url, {"status": 200, "body": "Answer is 1, then 2."})
    direct_vm.mock_llm(r".", '{"value": "2"}')
    second_id = contract.extract(
        evidence_urls=[url], extraction_instruction="the answer", expected_type="number"
    )

    latest = contract.get_latest_for_instruction("the answer")
    assert latest == second_id
    record = json.loads(contract.get_extraction(latest))
    assert record["canonical"]["value"] == "2"


def test_multi_url_sources_used(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    urls = [
        "https://example.com/one",
        "https://example.com/two",
        "https://example.com/three",
    ]
    for u in urls:
        direct_vm.mock_web(u, {"status": 200, "body": "Consistent value: 7"})
    direct_vm.mock_llm(r".", '{"value": "7"}')

    extraction_id = contract.extract(
        evidence_urls=urls,
        extraction_instruction="the consistent value",
        expected_type="number",
    )
    record = json.loads(contract.get_extraction(extraction_id))
    assert record["canonical"]["sources_used"] == 3
    assert record["evidence_urls"] == urls


def test_submitted_by_tracks_sender(direct_deploy, direct_vm, direct_alice, direct_bob):
    """direct_alice/direct_bob (gltest's create_address helper) yield raw
    bytes rather than a real Address object -- see genlayer-test-toolchain
    memory. Rather than fragile-match a specific string representation,
    assert submitted_by looks like a real checksummed address and that it
    genuinely tracks a sender change, which is what this field exists to
    record."""
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"

    direct_vm.mock_web(url, {"status": 200, "body": "Value: 5"})
    direct_vm.mock_llm(r".", '{"value": "5"}')
    direct_vm.sender = direct_alice
    alice_extraction_id = contract.extract(
        evidence_urls=[url], extraction_instruction="value as seen by alice", expected_type="number"
    )
    alice_record = json.loads(contract.get_extraction(alice_extraction_id))

    direct_vm.clear_mocks()
    direct_vm.mock_web(url, {"status": 200, "body": "Value: 5"})
    direct_vm.mock_llm(r".", '{"value": "5"}')
    direct_vm.sender = direct_bob
    bob_extraction_id = contract.extract(
        evidence_urls=[url], extraction_instruction="value as seen by bob", expected_type="number"
    )
    bob_record = json.loads(contract.get_extraction(bob_extraction_id))

    for submitted_by in (alice_record["submitted_by"], bob_record["submitted_by"]):
        assert submitted_by.startswith("0x")
        assert len(submitted_by) == 42
    assert alice_record["submitted_by"] != bob_record["submitted_by"]


# ---------------------------------------------------------------------------
# Input validation (deterministic, no nondet call reached)
# ---------------------------------------------------------------------------


def test_rejects_too_few_evidence_urls(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("evidence_urls must contain"):
        contract.extract(evidence_urls=[], extraction_instruction="x", expected_type="number")


def test_rejects_too_many_evidence_urls(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    urls = [f"https://example.com/{i}" for i in range(4)]
    with direct_vm.expect_revert("evidence_urls must contain"):
        contract.extract(evidence_urls=urls, extraction_instruction="x", expected_type="number")


def test_rejects_malformed_url(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("invalid evidence URL"):
        contract.extract(
            evidence_urls=["not-a-url"], extraction_instruction="x", expected_type="number"
        )


def test_rejects_duplicate_url(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    with direct_vm.expect_revert("duplicate evidence URL"):
        contract.extract(
            evidence_urls=[url, url], extraction_instruction="x", expected_type="number"
        )


def test_rejects_empty_instruction(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("extraction_instruction must not be empty"):
        contract.extract(
            evidence_urls=["https://example.com/a"],
            extraction_instruction="   ",
            expected_type="number",
        )


def test_rejects_unknown_expected_type(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("expected_type must be one of"):
        contract.extract(
            evidence_urls=["https://example.com/a"],
            extraction_instruction="x",
            expected_type="percentage",
        )


def test_get_extraction_unknown_id_raises(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("no extraction found for id"):
        contract.get_extraction("extraction-999")


def test_get_latest_for_instruction_unknown_raises(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert("no extraction found for instruction"):
        contract.get_latest_for_instruction("never asked")


# ---------------------------------------------------------------------------
# No-state-write-on-failure invariant
# ---------------------------------------------------------------------------


def test_no_state_written_when_fetch_unmocked(direct_deploy, direct_vm):
    """No web mock registered at all -> the fetch itself fails inside
    leader_fn, which must raise before any self.* write happens."""
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    with direct_vm.expect_revert():
        contract.extract(
            evidence_urls=["https://example.com/unmocked"],
            extraction_instruction="x",
            expected_type="number",
        )
    assert contract.get_extraction_count() == 0


def test_no_state_written_on_empty_fetch(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/empty"
    direct_vm.mock_web(url, {"status": 200, "body": ""})
    with direct_vm.expect_revert("evidence_fetch_empty"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="x", expected_type="number"
        )
    assert contract.get_extraction_count() == 0


def test_no_state_written_on_unnormalizable_number(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "No numeric answer here."})
    direct_vm.mock_llm(r".", '{"value": "not a number"}')

    with direct_vm.expect_revert("extraction_normalization_failed"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="a number", expected_type="number"
        )
    assert contract.get_extraction_count() == 0


def test_no_state_written_on_malformed_llm_json(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Some content."})
    direct_vm.mock_llm(r".", "this is not json at all")

    with direct_vm.expect_revert("extraction_normalization_failed"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="x", expected_type="number"
        )
    assert contract.get_extraction_count() == 0


def test_no_state_written_on_missing_value_field(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Some content."})
    direct_vm.mock_llm(r".", '{"answer": "42"}')

    with direct_vm.expect_revert("extraction_normalization_failed"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="x", expected_type="number"
        )
    assert contract.get_extraction_count() == 0


def test_invalid_date_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Sometime in spring."})
    direct_vm.mock_llm(r".", '{"value": "not-a-date"}')

    with direct_vm.expect_revert("extraction_normalization_failed"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="the date", expected_type="date"
        )
    assert contract.get_extraction_count() == 0


def test_invalid_boolean_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    url = "https://example.com/a"
    direct_vm.mock_web(url, {"status": 200, "body": "Ambiguous outcome."})
    direct_vm.mock_llm(r".", '{"value": "maybe"}')

    with direct_vm.expect_revert("extraction_normalization_failed"):
        contract.extract(
            evidence_urls=[url], extraction_instruction="did it happen", expected_type="boolean"
        )
    assert contract.get_extraction_count() == 0


# ---------------------------------------------------------------------------
# Pure unit tests of the deterministic normalization helpers themselves
# ---------------------------------------------------------------------------


def test_normalize_number_unit(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")  # ensures the module is loaded
    mod = _module()
    assert mod._normalize_number("42") == "42"
    assert mod._normalize_number("42.50") == "42.5"
    assert mod._normalize_number("42.00") == "42"
    assert mod._normalize_number("$1,234.5") == "1234.5"
    assert mod._normalize_number("-0.0") == "0"
    assert mod._normalize_number(100) == "100"
    with pytest.raises(ValueError):
        mod._normalize_number("not a number")
    with pytest.raises(ValueError):
        mod._normalize_number(float("inf"))


def test_normalize_date_unit(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    mod = _module()
    assert mod._normalize_date("2024-01-15") == "2024-01-15"
    with pytest.raises(ValueError):
        mod._normalize_date("January 15, 2024")
    with pytest.raises(ValueError):
        mod._normalize_date("2024-02-30")


def test_normalize_boolean_unit(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    mod = _module()
    assert mod._normalize_boolean("true") == "true"
    assert mod._normalize_boolean("Yes") == "true"
    assert mod._normalize_boolean("0") == "false"
    assert mod._normalize_boolean(False) == "false"
    with pytest.raises(ValueError):
        mod._normalize_boolean("unsure")


def test_normalize_short_string_unit(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT_PATH, sdk_version="v0.2.16")
    mod = _module()
    assert mod._normalize_short_string("  Paris   France  ") == "Paris France"
    assert mod._normalize_short_string("x" * 500) == "x" * 200
    with pytest.raises(ValueError):
        mod._normalize_short_string("   ")
