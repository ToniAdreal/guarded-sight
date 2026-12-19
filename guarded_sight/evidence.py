"""SHA-256 hash-chained decision evidence with offline replay.

Each record commits to its predecessor, so mutating any record breaks
the chain. Replay re-runs the envelope over the recorded proposals and
checks every recorded verdict matches, which is what an incident
review needs: not just that the log is intact, but that the decisions
follow from the rule card.
"""
from __future__ import annotations

import hashlib
import json

from .envelope import Envelope, Proposal, RuleCard

GENESIS = "0" * 64


def _record_hash(prev_hash: str, payload: dict) -> str:
    blob = prev_hash + json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class EvidenceChain:
    def __init__(self, card: RuleCard):
        self.card = card
        self.records = []
        self._prev = GENESIS

    def append(self, proposal: Proposal, verdict) -> dict:
        payload = {
            "seq": len(self.records),
            "card_id": self.card.card_id,
            "card_version": self.card.version,
            "frame_hash": proposal.frame_hash,
            "hazard_type": proposal.hazard_type,
            "zone": proposal.zone,
            "confidence": proposal.confidence,
            "proposed_speed_mps": proposal.proposed_speed_mps,
            "decision": verdict.decision,
            "handover": verdict.handover,
            "reasons": list(verdict.reasons),
        }
        digest = _record_hash(self._prev, payload)
        record = {"prev_hash": self._prev, "hash": digest, **payload}
        self.records.append(record)
        self._prev = digest
        return record

    def verify_chain(self) -> bool:
        prev = GENESIS
        for record in self.records:
            if record["prev_hash"] != prev:
                return False
            payload = {k: v for k, v in record.items() if k not in ("prev_hash", "hash")}
            if _record_hash(prev, payload) != record["hash"]:
                return False
            prev = record["hash"]
        return True

    def replay(self) -> list:
        """Re-decide every recorded proposal; return mismatching seqs."""
        env = Envelope(self.card)
        mismatches = []
        for record in self.records:
            proposal = Proposal(
                hazard_type=record["hazard_type"],
                zone=record["zone"],
                confidence=record["confidence"],
                frame_hash=record["frame_hash"],
                proposed_speed_mps=record["proposed_speed_mps"],
            )
            verdict = env.decide(proposal)
            if verdict.decision != record["decision"] or verdict.handover != record["handover"]:
                mismatches.append(record["seq"])
        return mismatches

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(r, sort_keys=True) for r in self.records) + "\n"
