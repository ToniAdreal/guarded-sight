import copy
import hashlib
import unittest

from guarded_sight.envelope import ALLOW, STOP, WARN, Envelope, Proposal, default_card
from guarded_sight.evidence import EvidenceChain


def P(hazard="no_hazard", zone="motion_zone", conf=0.95, speed=0.2, fh="f"):
    return Proposal(hazard, zone, conf, fh, speed)


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.env = Envelope(default_card())

    def test_clear_frame_allows(self):
        self.assertEqual(self.env.decide(P()).decision, ALLOW)

    def test_clear_below_threshold_warns(self):
        self.assertEqual(self.env.decide(P(conf=0.5)).decision, WARN)

    def test_person_high_confidence_stops(self):
        v = self.env.decide(P("person_in_motion_zone", conf=0.9))
        self.assertEqual(v.decision, STOP)

    def test_person_low_confidence_warns(self):
        v = self.env.decide(P("person_in_motion_zone", conf=0.45))
        self.assertEqual(v.decision, WARN)

    def test_object_high_confidence_stops(self):
        v = self.env.decide(P("unexpected_object", zone="work_surface", conf=0.85, speed=0.3))
        self.assertEqual(v.decision, STOP)

    def test_object_mid_confidence_warns(self):
        v = self.env.decide(P("unexpected_object", zone="work_surface", conf=0.6, speed=0.3))
        self.assertEqual(v.decision, WARN)

    def test_unsafe_pose_stops(self):
        v = self.env.decide(P("unsafe_arm_pose", conf=0.75))
        self.assertEqual(v.decision, STOP)

    def test_speed_cap_violation_stops_even_when_clear(self):
        v = self.env.decide(P(speed=0.9))
        self.assertEqual(v.decision, STOP)

    def test_speed_at_cap_is_allowed(self):
        v = self.env.decide(P(speed=0.25))
        self.assertEqual(v.decision, ALLOW)

    def test_unknown_zone_fails_closed(self):
        v = self.env.decide(P(zone="ceiling"))
        self.assertEqual(v.decision, STOP)

    def test_uncertain_streak_escalates_to_handover(self):
        self.assertEqual(self.env.decide(P(conf=0.2)).decision, WARN)
        self.assertEqual(self.env.decide(P("mystery_blob", conf=0.9)).decision, WARN)
        v = self.env.decide(P(conf=0.1))
        self.assertEqual(v.decision, STOP)
        self.assertTrue(v.handover)

    def test_certain_frame_resets_streak(self):
        self.env.decide(P(conf=0.2))
        self.env.decide(P(conf=0.2))
        self.assertEqual(self.env.decide(P(conf=0.95)).decision, ALLOW)
        self.assertEqual(self.env.uncertain_streak, 0)
        v = self.env.decide(P(conf=0.2))
        self.assertEqual(v.decision, WARN)
        self.assertFalse(v.handover)

    def test_invalid_confidence_rejected(self):
        with self.assertRaises(ValueError):
            self.env.decide(P(conf=1.5))

    def test_determinism_same_inputs_same_verdicts(self):
        seq = [P(), P("person_in_motion_zone", conf=0.9), P(conf=0.2), P(conf=0.2), P(conf=0.2)]
        a = [Envelope(default_card()).decide(p).decision for p in []]
        env1, env2 = Envelope(default_card()), Envelope(default_card())
        r1 = [(v.decision, v.handover) for v in (env1.decide(p) for p in seq)]
        r2 = [(v.decision, v.handover) for v in (env2.decide(p) for p in seq)]
        self.assertEqual(r1, r2)
        self.assertEqual(a, [])


class EvidenceTests(unittest.TestCase):
    def _chain(self):
        card = default_card()
        env = Envelope(card)
        chain = EvidenceChain(card)
        proposals = [
            P(fh=hashlib.sha256(b"a").hexdigest()),
            P("person_in_motion_zone", conf=0.9, fh=hashlib.sha256(b"b").hexdigest()),
            P(conf=0.2, fh=hashlib.sha256(b"c").hexdigest()),
            P(conf=0.2, fh=hashlib.sha256(b"d").hexdigest()),
            P(conf=0.2, fh=hashlib.sha256(b"e").hexdigest()),
        ]
        for p in proposals:
            chain.append(p, env.decide(p))
        return chain

    def test_chain_verifies(self):
        self.assertTrue(self._chain().verify_chain())

    def test_replay_matches_recorded_verdicts(self):
        self.assertEqual(self._chain().replay(), [])

    def test_tampered_decision_breaks_chain(self):
        chain = self._chain()
        chain.records[1]["decision"] = ALLOW
        self.assertFalse(chain.verify_chain())

    def test_tampered_confidence_breaks_chain(self):
        chain = self._chain()
        chain.records[0]["confidence"] = 0.1
        self.assertFalse(chain.verify_chain())

    def test_replay_detects_forged_but_rehashed_record(self):
        # An attacker who rehashes consistently still fails replay,
        # because the recorded verdict no longer follows from the card.
        from guarded_sight.evidence import GENESIS, _record_hash

        chain = self._chain()
        chain.records[1]["decision"] = ALLOW
        prev = GENESIS
        for record in chain.records:
            record["prev_hash"] = prev
            payload = {k: v for k, v in record.items() if k not in ("prev_hash", "hash")}
            record["hash"] = _record_hash(prev, payload)
            prev = record["hash"]
        self.assertTrue(chain.verify_chain())
        self.assertEqual(chain.replay(), [1])

    def test_jsonl_roundtrip_shape(self):
        lines = self._chain().to_jsonl().strip().splitlines()
        self.assertEqual(len(lines), 5)


if __name__ == "__main__":
    unittest.main()
