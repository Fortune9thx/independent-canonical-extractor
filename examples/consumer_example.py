# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""
consumer_example.py -- illustrative reference only, not part of this
repository's tested/linted deliverable set.

Shows how a downstream Intelligent Contract composes with
IndependentCanonicalExtractor as a shared evidence-extraction primitive:
read an already-agreed canonical value via a cross-contract .view() call
(read-only cross-contract calls are supported), and gate purely
deterministic local logic on it.

Two deliberate design choices worth noting for anyone building on this
pattern:

1. This example never *triggers* an extraction itself via a cross-contract
   write. Cross-contract write calls have known limitations on the current
   Bradbury GenVM build (they can silently no-op), so the correct
   integration pattern is: the caller submits `extract(...)` as their own
   direct top-level transaction against IndependentCanonicalExtractor, then
   this consumer contract (or the same caller) reads the result via a
   separate `.view()` call once that transaction has finalized.
2. Reading `PriceGatedAction.check_threshold(...)` below performs no
   non-deterministic work of its own -- it is a plain view method that
   trusts IndependentCanonicalExtractor's own already-agreed storage.
   Composability here is "read a value another contract's consensus
   already settled," not "extend someone else's non-deterministic round."
"""

from genlayer import *
import json
import decimal


class PriceGatedAction(gl.Contract):
    extractor_address: str

    def __init__(self, extractor_address: str):
        self.extractor_address = extractor_address

    @gl.public.view
    def check_threshold(self, instruction: str, min_value: str) -> bool:
        """Returns True if the latest agreed canonical numeric value for
        `instruction` (as extracted by IndependentCanonicalExtractor) is
        greater than or equal to `min_value`. Both are compared as
        decimal.Decimal to avoid float imprecision, mirroring the
        extractor's own normalization approach."""
        extractor = gl.get_contract_at(Address(self.extractor_address))

        extraction_id = extractor.view().get_latest_for_instruction(instruction)
        record = json.loads(extractor.view().get_extraction(extraction_id))

        canonical = record["canonical"]
        if canonical["type"] != "number":
            raise gl.vm.UserError(
                f"instruction {instruction!r} did not resolve to a number "
                f"(got type={canonical['type']!r})"
            )

        return decimal.Decimal(canonical["value"]) >= decimal.Decimal(min_value)
