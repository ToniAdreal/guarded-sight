"""Staged bench scenarios: deterministic, no camera, no model.

Run: python3 -m guarded_sight.demo
Prints one line per frame and verifies the evidence chain + replay.
Frame hashes are synthetic stand-ins for camera-frame hashes; no
detection accuracy is claimed anywhere in this prototype.
"""
from __future__ import annotations

import hashlib

from .envelope import Envelope, Proposal, default_card
from .evidence import EvidenceChain

SCENARIOS = [
    ("clear cell, arm moving slowly", Proposal("no_hazard", "motion_zone", 0.95, "", 0.2)),
    ("person steps into motion zone", Proposal("person_in_motion_zone", "motion_zone", 0.9, "", 0.2)),
    ("possible person, weak signal", Proposal("person_in_motion_zone", "motion_zone", 0.45, "", 0.2)),
    ("foreign object on work surface", Proposal("unexpected_object", "work_surface", 0.85, "", 0.3)),
    ("arm pose unsafe near operator", Proposal("unsafe_arm_pose", "motion_zone", 0.75, "", 0.2)),
    ("speed above zone cap", Proposal("no_hazard", "motion_zone", 0.95, "", 0.9)),
    ("unmapped zone reported", Proposal("no_hazard", "ceiling", 0.95, "", 0.1)),
    ("occluded view, frame 1", Proposal("no_hazard", "motion_zone", 0.2, "", 0.2)),
    ("occluded view, frame 2", Proposal("mystery_blob", "motion_zone", 0.9, "", 0.2)),
    ("occluded view, frame 3", Proposal("no_hazard", "motion_zone", 0.1, "", 0.2)),
    ("view restored, clear again", Proposal("no_hazard", "motion_zone", 0.98, "", 0.2)),
]


def run() -> int:
    card = default_card()
    env = Envelope(card)
    chain = EvidenceChain(card)
    print(f"card {card.card_id} v{card.version} author={card.author_role}")
    for i, (label, base) in enumerate(SCENARIOS):
        frame_hash = hashlib.sha256(f"synthetic-frame-{i}".encode()).hexdigest()
        proposal = Proposal(
            base.hazard_type, base.zone, base.confidence, frame_hash, base.proposed_speed_mps
        )
        verdict = env.decide(proposal)
        chain.append(proposal, verdict)
        flag = " HANDOVER" if verdict.handover else ""
        print(f"{i:02d} {verdict.decision:5s}{flag}  {label}: {'; '.join(verdict.reasons)}")
    ok_chain = chain.verify_chain()
    mismatches = chain.replay()
    print(f"evidence chain intact: {ok_chain}")
    print(f"replay mismatches: {mismatches}")
    return 0 if ok_chain and not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(run())
