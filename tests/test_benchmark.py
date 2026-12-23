import unittest

from guarded_sight.benchmark import (
    generate_stream, invariant_violations, run_benchmark)
from guarded_sight.envelope import ALLOW, Proposal, Verdict, default_card


class TestBenchmark(unittest.TestCase):
    def test_stream_is_deterministic(self):
        self.assertEqual(generate_stream(50), generate_stream(50))

    def test_stream_differs_by_seed(self):
        self.assertNotEqual(generate_stream(50, seed=1),
                            generate_stream(50, seed=2))

    def test_no_invariant_violations_over_stream(self):
        r = run_benchmark(frames=2000)
        self.assertEqual(r["invariant_violations"], [])
        self.assertTrue(r["chain_ok"])
        self.assertEqual(r["replay_mismatches"], [])
        self.assertEqual(sum(r["counts"].values()), 2000)

    def test_invariant_catches_forged_allow(self):
        card = default_card()
        bad = Proposal("person_in_motion_zone", "motion_zone", 0.95, "x", 0.1)
        self.assertTrue(invariant_violations(card, bad, Verdict(ALLOW, ())))

    def test_invariant_catches_speed_and_unknown_zone(self):
        card = default_card()
        fast = Proposal("no_hazard", "motion_zone", 0.95, "x", 0.9)
        lost = Proposal("no_hazard", "ceiling", 0.95, "x", 0.1)
        self.assertTrue(invariant_violations(card, fast, Verdict(ALLOW, ())))
        self.assertTrue(invariant_violations(card, lost, Verdict(ALLOW, ())))

    def test_latency_budget_well_under_frame_interval(self):
        # Decision layer must be negligible next to a 30 fps frame
        # budget (33 ms); assert p95 under 1 ms on any host.
        r = run_benchmark(frames=2000)
        self.assertLess(r["decide_us_p95"], 1000.0)


if __name__ == "__main__":
    unittest.main()
