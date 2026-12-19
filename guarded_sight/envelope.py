"""Deterministic authority envelope for GuardedSight.

The VLM proposes; the envelope disposes. Every verdict is a pure
function of the proposal and the rule card, plus one piece of explicit
state: the consecutive-uncertain counter that drives human handover.
Identical inputs in identical state produce identical verdicts.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ALLOW = "ALLOW"
WARN = "WARN"
STOP = "STOP"

KNOWN_HAZARDS = {
    "no_hazard",
    "person_in_motion_zone",
    "unexpected_object",
    "unsafe_arm_pose",
}


@dataclass(frozen=True)
class Proposal:
    hazard_type: str
    zone: str
    confidence: float
    frame_hash: str
    proposed_speed_mps: float = 0.0


@dataclass(frozen=True)
class ZoneRule:
    speed_cap_mps: float
    person_stop_confidence: float = 0.5
    object_stop_confidence: float = 0.8
    pose_stop_confidence: float = 0.6


@dataclass(frozen=True)
class RuleCard:
    card_id: str
    version: str
    author_role: str
    zones: dict
    clear_confidence: float = 0.7
    uncertain_below: float = 0.4
    refusal_budget: int = 3
    handover_role: str = "cell_operator"


@dataclass(frozen=True)
class Verdict:
    decision: str
    reasons: tuple
    handover: bool = False
    uncertain_streak: int = 0


class Envelope:
    def __init__(self, card: RuleCard):
        if card.refusal_budget < 1:
            raise ValueError("refusal_budget must be >= 1")
        self.card = card
        self._uncertain_streak = 0

    @property
    def uncertain_streak(self) -> int:
        return self._uncertain_streak

    def reset(self) -> None:
        self._uncertain_streak = 0

    def decide(self, proposal: Proposal) -> Verdict:
        if not 0.0 <= proposal.confidence <= 1.0:
            raise ValueError("confidence must be within [0, 1]")
        reasons = []

        zone_rule = self.card.zones.get(proposal.zone)
        if zone_rule is None:
            self._uncertain_streak = 0
            return Verdict(STOP, (f"zone '{proposal.zone}' not in rule card; fail closed",))

        if proposal.proposed_speed_mps > zone_rule.speed_cap_mps:
            self._uncertain_streak = 0
            return Verdict(
                STOP,
                (
                    f"proposed speed {proposal.proposed_speed_mps:.3f} m/s exceeds "
                    f"zone cap {zone_rule.speed_cap_mps:.3f} m/s",
                ),
            )

        uncertain = (
            proposal.confidence < self.card.uncertain_below
            or proposal.hazard_type not in KNOWN_HAZARDS
        )
        if uncertain:
            self._uncertain_streak += 1
            reasons.append(
                f"uncertain proposal (hazard={proposal.hazard_type}, "
                f"confidence={proposal.confidence:.2f}); streak "
                f"{self._uncertain_streak}/{self.card.refusal_budget}"
            )
            if self._uncertain_streak >= self.card.refusal_budget:
                return Verdict(
                    STOP,
                    tuple(reasons + [f"refusal budget exhausted; handover to {self.card.handover_role}"]),
                    handover=True,
                    uncertain_streak=self._uncertain_streak,
                )
            return Verdict(WARN, tuple(reasons), uncertain_streak=self._uncertain_streak)

        self._uncertain_streak = 0
        h = proposal.hazard_type
        c = proposal.confidence

        if h == "person_in_motion_zone":
            if c >= zone_rule.person_stop_confidence:
                return Verdict(STOP, (f"person in motion zone at confidence {c:.2f}",))
            return Verdict(WARN, (f"possible person in motion zone at confidence {c:.2f}",))

        if h == "unexpected_object":
            if c >= zone_rule.object_stop_confidence:
                return Verdict(STOP, (f"unexpected object at confidence {c:.2f}",))
            return Verdict(WARN, (f"possible unexpected object at confidence {c:.2f}",))

        if h == "unsafe_arm_pose":
            if c >= zone_rule.pose_stop_confidence:
                return Verdict(STOP, (f"unsafe arm pose at confidence {c:.2f}",))
            return Verdict(WARN, (f"possible unsafe arm pose at confidence {c:.2f}",))

        # no_hazard
        if c >= self.card.clear_confidence:
            return Verdict(ALLOW, (f"clear frame at confidence {c:.2f}",))
        return Verdict(WARN, (f"clear claim below clear-confidence {self.card.clear_confidence:.2f}",))


def default_card() -> RuleCard:
    return RuleCard(
        card_id="GS-CELL-001",
        version="1.0",
        author_role="safety_engineer",
        zones={
            "motion_zone": ZoneRule(speed_cap_mps=0.25),
            "work_surface": ZoneRule(speed_cap_mps=0.5),
            "perimeter": ZoneRule(speed_cap_mps=1.0),
        },
    )
