# RES-908 terminal disposition matrix (amendment 3)

Rules v2 `0fb838a8` (unchanged) + amendment 3 `e3184aba` (file `c5b177d5`). Eight known manufactured development controls; C0/C1 software and manufactured-model evidence only; not blind, not empirical.

| package | case | evaluation | verdict | terminal disposition |
|---|---|---|---|---|
| `827b4359` | guide | `res908v3-guide_827b4359-c5b177d5351f-ac502a85c961` | PASS | VERIFIED_POSITIVE_COMPARISON: clock, FORCE observation and planar instrument model, guide displacement, guided event brackets (onset, reversal, termination contained); mechanics, COM, power, RFD and impact refused as expected |
| `9f0b6d0a` | jitter | `res908v3-jitter_9f0b6d0a-c5b177d5351f-ea3878aab998` | PASS | VERIFIED_POSITIVE_COMPARISON in sample-identity coordinates (FORCE, planar model, guided event brackets) plus VERIFIED_EXPECTED_REFUSAL of deterministic coupled timing; nominal labels carry no physical-time accuracy (ADJUDICATED_OBSERVABILITY_LIMITATION) |
| `02b17a33` | release | `res908v3-release_02b17a33-c5b177d5351f-211d8b0fdd47` | PASS | VERIFIED_POSITIVE_COMPARISON of pre-release observation-domain FORCE (evaluator-selected retrospective window, product kernel) and pre-release cable containment; post-release mechanics unsupported (producer NUMERICAL_NOT_QUALIFIED); no autonomous release detection claimed (ADJUDICATED_OBSERVABILITY_LIMITATION: grasp-contact loss is not observable from FORCE/LPT) |
| `bce24d2c` | slack | `res908v3-slack_bce24d2c-c5b177d5351f-9f59c7eaac20` | PASS | VERIFIED_EXPECTED_REFUSAL of whole-record vertical reconstruction (corrected slack evidence) plus VERIFIED_POSITIVE_COMPARISON of clock and FORCE incl. the planar instrument model |
| `19759f46` | spatial | `res908v2-spatial_19759f46-2b88c2b6ccd9-r2-27ef08e352ef` | PASS | VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged) |
| `bff17ec3` | spatial | `res908v2-spatial_bff17ec3-2b88c2b6ccd9-r2-8cc582218389` | PASS | VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged) |
| `ea5349b7` | spatial | `res908v2-spatial_ea5349b7-2b88c2b6ccd9-r2-00643212c4f9` | PASS | VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged) |
| `bd2bd8c0` | taut | `res908v3-taut_bd2bd8c0-c5b177d5351f-2f4b632e1e74` | PASS | VERIFIED_POSITIVE_COMPARISON: clock, cable interval containment, FORCE and planar instrument model; COM, 3D trajectory and power refused as expected |

Implementation defects remaining in this bounded scope: none identified.
