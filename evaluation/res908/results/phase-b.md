# RES-908 Phase B (protected, class B) gate result

Spec `e347044aa6313377339506e3c78b087a173d9645e569e6776a45b299512b21ea`. Gate state: **GATE_PASSED_REFERENCES_UNAVAILABLE**. Flag `RES908_PROTECTED_PHASE=1`, spec hash matched.

## Why Phase B is blocked

- The gate passes the flag and hash checks, then each case's reference is requested from the lake protected store (`protected/objects/sha256`, `protected/references`). Both are empty (0 registered objects). Under `docs/lake/README.md`, the reference steward must register the exact reference before evaluation.
- The TRUTH artifacts exist only in producer working replicas (`BioSynGenBenchmark/runs/i3/res524/working/*/replica-*/TRUTH` and `runs/i3/res840/working/*/TRUTH`). They are not lake custody, and the spec requires lake TRUTH. They were not opened or used.
- No protected value was read. `protected_values_read: 0`.
- `publish-evaluation` requires `protected_reference` to exist in the protected object store (`biosyngen_benchmark/lake_results.py`), so step 5 cannot run either.

## Items determined without protected data

| case | quantity | status | reason |
|---|---|---|---|
| guide_827b4359 | CLOCK_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | true relative map needs protected clock parameters |
| guide_827b4359 | EVENT_BRACKET_B | **NOT_EMITTED** | no event brackets emitted by the consumer bundle |
| jitter_9f0b6d0a | CLOCK_CONTAINMENT_B | **NOT_APPLICABLE** | consumer refused the clock; no coupled map emitted |
| jitter_9f0b6d0a | EVENT_BRACKET_B | **NOT_EMITTED** | no event brackets emitted by the consumer bundle |
| release_02b17a33 | CLOCK_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | true relative map needs protected clock parameters |
| release_02b17a33 | CABLE_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | protected attachment height and solver frames needed |
| release_02b17a33 | FORCE_STATS_B_MODEL | **BLOCKED_PROTECTED_REFERENCE** | model values need protected true sample times |
| slack_bce24d2c | CLOCK_CONTAINMENT_B | **NOT_EMITTED** | no clock receipt to contain (no clock receipt or timing refusal emitted for this case) |
| spatial_19759f46 | CLOCK_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | true relative map needs protected clock parameters |
| spatial_19759f46 | CABLE_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | protected attachment height and solver frames needed |
| spatial_19759f46 | FORCE_STATS_B_MODEL | **BLOCKED_PROTECTED_REFERENCE** | model values need protected true sample times |
| spatial_bff17ec3 | CLOCK_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | true relative map needs protected clock parameters |
| spatial_bff17ec3 | CABLE_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | protected attachment height and solver frames needed |
| spatial_bff17ec3 | FORCE_STATS_B_MODEL | **BLOCKED_PROTECTED_REFERENCE** | model values need protected true sample times |
| spatial_ea5349b7 | CLOCK_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | true relative map needs protected clock parameters |
| spatial_ea5349b7 | CABLE_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | protected attachment height and solver frames needed |
| spatial_ea5349b7 | FORCE_STATS_B_MODEL | **BLOCKED_PROTECTED_REFERENCE** | model values need protected true sample times |
| taut_bd2bd8c0 | CLOCK_CONTAINMENT_B | **NOT_EMITTED** | no clock receipt to contain (no clock receipt or timing refusal emitted for this case) |
| taut_bd2bd8c0 | CABLE_CONTAINMENT_B | **BLOCKED_PROTECTED_REFERENCE** | protected attachment height and solver frames needed |

## Unlock requirements

- reference steward registers each case's protected reference object in the lake protected store
- protected key names confirmed from producer code: frames[].t and frames[].bar_frame (spec: resolve_at_protected_phase_from_code)
- spatial force filter model and event brackets confirmed (PREP_REPORT open items)

## Class B quantities still open

- CLOCK_CONTAINMENT_B: guide, spatial x4, release (6 cases). Needs the registered TRUTH clock parameters and the true relative map check (`references.relative_map_check`).
- CABLE_CONTAINMENT_B: taut, spatial x4 (release pre-release window). Needs protected attachment heights; `frames[].t` key is still marked resolve_at_protected_phase_from_code in the spec.
- FORCE_STATS_B_MODEL: spatial x4. Needs protected true sample times and the declared filter model (spec open item).
- EVENT_BRACKET_B: NOT_EMITTED for guide and jitter (the consumer emits no brackets), so no protected reference is needed.

