# GuardedSight

An offline VLM safety monitor for robot workcells, built around one
rule: **the model proposes, the envelope disposes.**

A vision-language model watches the workcell camera and proposes a
hazard judgement (hazard type, zone, confidence). That proposal is
treated as an untrusted claim. A deterministic authority envelope,
authored as a versioned rule card by a named human role, turns it
into ALLOW / WARN / STOP. The VLM never actuates. Every proposal,
verdict, and action is appended to a SHA-256 hash-chained evidence
log that can be re-verified and replayed offline after an incident.

This repository is the decision-layer prototype prepared for the
DEEPX NPU Physical AI Challenge 2027 (LLM·VLM track, Raspberry Pi 5 +
DX-M1). The envelope and evidence layers run anywhere; the VLM front
end is designed to run on the DX-M1 NPU so frames never leave the
cell and the safety loop keeps working with the network down.

## What is implemented here

- `guarded_sight/envelope.py` — deterministic rule-card envelope:
  per-zone speed caps, per-hazard stop thresholds, fail-closed
  handling of unmapped zones, and a refusal budget that escalates
  repeated uncertain frames to a named human role instead of
  silently allowing motion.
- `guarded_sight/evidence.py` — hash-chained decision records with
  two independent checks: chain integrity (any mutation breaks the
  chain) and replay (every recorded verdict must re-derive from the
  rule card, so even a consistently re-hashed forgery is caught).
- `guarded_sight/demo.py` — 11 staged bench scenarios (clear cell,
  person in zone, foreign object, unsafe pose, speed-cap violation,
  unmapped zone, occluded view escalating to handover, recovery).

## Run it

```bash
python3 -m guarded_sight.demo
python3 -m unittest discover -s tests -v
```

## Test results (2026-12-19)

20 tests, all passing, verified in the working copy and in an
isolated copy. Coverage includes: ALLOW/WARN/STOP boundaries per
hazard, speed-cap enforcement on clear frames, fail-closed unknown
zones, refusal-budget escalation and streak reset, determinism
(identical inputs produce identical verdicts), chain tamper
detection, and replay detection of a re-hashed forged record.

## Honest scope

No camera, no VLM, and no NPU inference run in this prototype yet;
frame hashes in the demo are synthetic stand-ins. No detection
accuracy or latency figure is claimed. Those numbers will come from
bench tests on the DX-M1 kit during the challenge development
window, and only measured results will be reported.

## Related work by the same team

The envelope-plus-evidence pattern is reused from two shipped
open-source robot-safety prototypes: a bounded-authority runtime
with hash-chained gate evidence, and a six-law release gate for
social humanoids with per-behaviour runtime enforcement. GuardedSight
ports that verified decision layer to a real perception front end on
edge NPU hardware.

## Benchmark (2026-12-23)

`python3 -m guarded_sight.benchmark` runs a seeded, deterministic
5,000-frame proposal stream through the envelope and evidence chain.
Measured on the build host (decision layer only, no VLM inference):
ALLOW 140 / WARN 1,439 / STOP 3,421, 46 handovers, decide latency
p50 2.2 µs / p95 3.9 µs, ~364k decisions/s, evidence verify+replay
69 ms, and 0 violations of independently written safety invariants
(no ALLOW above a zone speed cap, in an unmapped zone, on a hazard
proposal, or below clear-confidence). Test suite is now 26 tests,
re-verified in an isolated copy.
