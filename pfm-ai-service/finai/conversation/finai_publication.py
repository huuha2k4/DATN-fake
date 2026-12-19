"""Private metadata for the authenticated Python-to-Spring transport.

This module does not change the Python response body or any public DTO. An
observed candidate is not authorization to publish it.
"""
from contextvars import ContextVar
from dataclasses import dataclass, field
import json
from typing import Any


HEADER = "X-Finora-Internal-Publication"


@dataclass
class PublicationObservation:
    successful_reads: int = 0
    receipts: set[str] = field(default_factory=set)
    lacks_receipt: bool = False
    category: str | None = None
    exact_text: bool = False
    paragraphs: list[tuple[str, frozenset[str], str | None]] = field(default_factory=list)

    def observe_read(self, facets, envelope):
        self.successful_reads += 1
        attached = {facet.authorization_receipt for facet in facets if facet.authorization_receipt}
        descriptor = envelope.get("evidence")
        if not facets and isinstance(descriptor, dict) and descriptor.get("profiles") == []:
            receipt = descriptor.get("receipt")
            if isinstance(receipt, str) and receipt:
                attached.add(receipt)
        self.receipts.update(attached)
        self.lacks_receipt |= not attached or any(not facet.authorization_receipt for facet in facets)

    def paragraph(self, text: str, receipts, row_resource=None):
        proofs = frozenset(receipts)
        self.paragraphs.append((text, proofs, row_resource if proofs else None))

    def describe(self, response: dict[str, Any]) -> str:
        if response.get("proposals") and response.get("draft"):
            raise ValueError("Conflicting FinAI response kinds")
        kind = ("PROPOSAL" if response.get("proposals") else "CLARIFICATION" if response.get("draft")
                else self.category or ("FACT_CANDIDATE" if self.successful_reads else "DATA_STATUS"))
        ordered = sorted(self.receipts)
        indices = {receipt: index for index, receipt in enumerate(ordered)}
        parts = []
        if self.paragraphs:
            from finai.agent.action_agent import _format_dates_ddmmyyyy

            rendered = [(text if self.exact_text else _format_dates_ddmmyyyy(text), refs, resource)
                        for text, refs, resource in self.paragraphs]
            if "\n".join(text for text, _, _ in rendered) == response.get("message"):
                parts = [{"lines": text.count("\n") + 1, "proofs": sorted(indices[ref] for ref in refs),
                          **({"rowResource": resource} if resource else {})}
                         for text, refs, resource in rendered]
        if kind == "FACT_CANDIDATE" and self.receipts and not parts:
            # Every personalized reply backed by a real transport must pass a
            # deterministic producer. An attached receipt by itself is insufficient.
            from finai.security.finai_read_safety import UNVERIFIED_REPLY
            response["message"] = UNVERIFIED_REPLY
            parts = [{"lines": 1, "proofs": []}]
        return json.dumps({"version": "finai-publication-observation-v1", "kind": kind,
                           "counts": {"read": self.successful_reads}, "receipts": ordered,
                           "incomplete": self.lacks_receipt, "parts": parts}, separators=(",", ":"))


active_observation = ContextVar("finai_publication_observation", default=None)


def observe_publication(invoke, arguments):
    observation = PublicationObservation()
    token = active_observation.set(observation)
    try:
        result = invoke(**arguments)
        return result, observation.describe(result)
    finally:
        active_observation.reset(token)
