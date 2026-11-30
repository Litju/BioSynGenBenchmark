# RES-908 disposition matrix (eight consumer attempts at 17437d00)

Spec `e347044aa6313377339506e3c78b087a173d9645e569e6776a45b299512b21ea`. One integrated head: consumer `17437d0078a1b64e47f39c0cd757beeba9435180`, native `7394f18b...`. Supersession: none of the 8 is superseded; the 5 spec-listed and 8 v2-listed superseded attempts are excluded.

Blindness: the guide (827b4359) clock B comparison is not blind with respect to the producer clock parameters, which were visible to the consumer in historical manifests and in pre-1.2 projections; the evaluated attempts were produced from P2B-CONSUMER-PROJECTION-1.2 projections without them, and the consumer code was reviewed not to read them. The eight packages are known development controls, not a blind benchmark or population validation.

Claim ceiling: the spec allows at most C0/C1 (software and manufactured only). Case-level ceiling is **C0** for all eight, because each has a FAIL or BLOCKED quantity. Quantity-level PASS verdicts are at most C1. Nothing here is C2 or physical validation.

## Per-case matrix

| case | attempt | A results | B results | refusal correctness | NOT_EMITTED / BLOCKED / N-A items | case ceiling |
|---|---|---|---|---|---|---|
| **Planar guide, res524 v3 (827b4359)** | `plate2bar-68b937d411bd-17437d00-2a86e2946802` | CLOCK_IDENT_A FAIL; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; GUIDE_ATTACHMENT_DISPLACEMENT_A NOT_EMITTED | CLOCK_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; EVENT_BRACKET_B NOT_EMITTED | REFUSAL_CODE_MATCH_B PASS; ANALYTICAL_MECHANICS PASS | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; GUIDE_ATTACHMENT_DISPLACEMENT_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; EVENT_BRACKET_B:NOT_EMITTED | C0 |
| **Planar guide, unbounded jitter control (9f0b6d0a)** | `plate2bar-775d6ccc9310-17437d00-a6c7d469f24f` | CLOCK_IDENT_A PASS; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED | CLOCK_CONTAINMENT_B NOT_APPLICABLE; EVENT_BRACKET_B NOT_EMITTED | REFUSAL_CODE_MATCH_B PASS | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:NOT_APPLICABLE; EVENT_BRACKET_B:NOT_EMITTED | C0 |
| **Planar cable slack control (bce24d2c)** | `plate2bar-1bafa0c37939-17437d00-7c23481943e1` | CLOCK_IDENT_A NOT_EMITTED; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_PROJECTION_WHOLE_RECORD FAIL | CLOCK_CONTAINMENT_B NOT_EMITTED | REFUSAL_CODE_MATCH_B FAIL | CLOCK_IDENT_A:NOT_EMITTED; FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:NOT_EMITTED | C0 |
| **Planar cable taut (bd2bd8c0)** | `plate2bar-6b9df927a286-17437d00-bcd7fb8870e8` | CLOCK_IDENT_A NOT_EMITTED; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_DZ_NOMINAL_A FAIL; CABLE_INTERVAL_SOUND_A PASS | CLOCK_CONTAINMENT_B NOT_EMITTED; CABLE_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE | REFUSAL_CODE_MATCH_B PASS; COM_3D_POWER PASS | CLOCK_IDENT_A:NOT_EMITTED; FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:NOT_EMITTED; CABLE_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE | C0 |
| **Spatial hold, nominal_0p3s_red_window (ea5349b7)** | `plate2bar-e226e5f3ab4e-17437d00-28b356818851` | CLOCK_IDENT_A PASS; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_DZ_NOMINAL_A PASS; CABLE_INTERVAL_SOUND_A PASS | CLOCK_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL BLOCKED_PROTECTED_REFERENCE | REFUSAL_CODE_MATCH_B FAIL | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL:BLOCKED_PROTECTED_REFERENCE | C0 |
| **Spatial hold, bar_push_40N_50ms (bff17ec3)** | `plate2bar-e80210d1da95-17437d00-041ca2e1e01b` | CLOCK_IDENT_A FAIL; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_DZ_NOMINAL_A PASS; CABLE_INTERVAL_SOUND_A PASS | CLOCK_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL BLOCKED_PROTECTED_REFERENCE | REFUSAL_CODE_MATCH_B FAIL | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL:BLOCKED_PROTECTED_REFERENCE | C0 |
| **Spatial hold, pelvis_push_60N_100ms (19759f46)** | `plate2bar-bf0047ed8081-17437d00-4b59fa6017c3` | CLOCK_IDENT_A FAIL; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A NOT_EMITTED; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_DZ_NOMINAL_A PASS; CABLE_INTERVAL_SOUND_A PASS | CLOCK_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL BLOCKED_PROTECTED_REFERENCE | REFUSAL_CODE_MATCH_B FAIL | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:NOT_EMITTED; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CLOCK_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL:BLOCKED_PROTECTED_REFERENCE | C0 |
| **Spatial controlled release, finger_release_at_1s (02b17a33)** | `plate2bar-73ce66cf8b20-17437d00-073a1e0b11b9` | CLOCK_IDENT_A FAIL; FORCE_SAMPLE_IDENTITY_A NOT_EMITTED; FORCE_STATS_A BLOCKED_PROTECTED_WINDOW; LPT_SAMPLE_IDENTITY_A NOT_EMITTED; CABLE_DZ_NOMINAL_A BLOCKED_PROTECTED_WINDOW; CABLE_INTERVAL_SOUND_A BLOCKED_PROTECTED_WINDOW | CLOCK_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL BLOCKED_PROTECTED_REFERENCE | REFUSAL_CODE_MATCH_B FAIL; POST_RELEASE_MECHANICS PASS | FORCE_SAMPLE_IDENTITY_A:NOT_EMITTED; FORCE_STATS_A:BLOCKED_PROTECTED_WINDOW; LPT_SAMPLE_IDENTITY_A:NOT_EMITTED; CABLE_DZ_NOMINAL_A:BLOCKED_PROTECTED_WINDOW; CABLE_INTERVAL_SOUND_A:BLOCKED_PROTECTED_WINDOW; CLOCK_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; CABLE_CONTAINMENT_B:BLOCKED_PROTECTED_REFERENCE; FORCE_STATS_B_MODEL:BLOCKED_PROTECTED_REFERENCE | C0 |

## Refusal correctness notes

- Guide, taut and release: typed scope refusals (`SCOPE_NOT_ADMITTED`, `MECHANICAL_OBSERVABILITY_INSUFFICIENT`) are the expected out-of-scope dispositions. ANALYTICAL_MECHANICS passes with no mechanics claim emitted.
- Jitter: `UNBOUNDED_SAMPLE_JITTER_DECLARED` as expected. No coupled clock map emitted.
- Slack: the whole-record refusal is semantically correct (2272 slack samples, no vertical emitted), but the code is `CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED`, not the spec/producer `SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED`. FAIL on exact match.
- Spatial x4 and release: `PROCESSING_STATE_UNSUPPORTED` refuses the consumer numerical analysis product because the spatial force source declares no processing state. Force observations are still emitted. FAIL under NO_REFUSAL_REQUIRED.

## Diagnosed items (details in results/phase-a.md)

- Taut nominal cable FAIL: consumer clamps negative inclination to [0, pi] for the nominal (892 samples). With that clamp, all 6000 samples match.
- Clock FAILs on guide: centre convention (consumer nominal, not centroid). Margin -5.2e-13 s. Soundness holds about the consumer's own centre.
- Clock FAILs on spatial bff, 19759 and release: consumer beta upper bound rounded outward by 1 ulp (contains exact; not equal).
- Clock NOT_EMITTED on taut and slack: the consumer ran no timing admission for these packages, while the spec expects ADMITTED.
- FORCE_STATS_A shows NOT_EMITTED overall for every case because some metrics are absent, but every emitted metric passes (left/right means and peaks everywhere; left/right integrals for planar taut, slack and spatial). Absent: total peak and total integral in all cases; left/right integrals for the guide and jitter (no integral emitted on the analysis path); total mean for the guide and jitter. Guide FORCE_SUM_DIFFERENCE value 928.19 N does not equal the reference total mean 931.63 N, so it was not mapped.

## Class counts

| class | status | count |
|---|---|---|
| A | BLOCKED_PROTECTED_WINDOW | 3 |
| A | FAIL | 6 |
| A | NOT_EMITTED | 26 |
| A | PASS | 9 |
| B | BLOCKED_PROTECTED_REFERENCE | 14 |
| B | FAIL | 5 |
| B | NOT_APPLICABLE | 1 |
| B | NOT_EMITTED | 4 |
| B | PASS | 6 |

Class C (empirical validation): NOT_PERFORMED (spec). No physical or real paired study in scope.

## Publication (lake)

- `publish-evaluation` was not run. It requires the protected reference object in the lake protected store, and that store is empty. Without a registered reference, no EvaluationReceipt can bind. Readback: not applicable.

