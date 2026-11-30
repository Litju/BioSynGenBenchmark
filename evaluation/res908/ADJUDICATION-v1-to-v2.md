# RES-908 adjudication: v1 to v2

This record is additive. It lists each v1 FAIL and NOT_EMITTED item (and the v1 protected items that were BLOCKED or NOT_EMITTED), the owner-approved correction that applies, and the v2 disposition.

**These amendments were made after Phase A of v1 and before any protected reference access. v1 specification, hash and results are preserved unchanged.**

- v1 spec: `evaluation/res908/spec-v1.json`, `spec_sha256` `e347044aa6313377339506e3c78b087a173d9645e569e6776a45b299512b21ea` (unchanged file and hash).
- v2 spec: `evaluation/res908/spec-v2.json`, `spec_sha256` `637254647327fa9c14c2391d32eb54c856cf677dce5e7ae66fea061f4cfe6fd8`, file digest in `spec-v2.sha256`.

## Owner-approved corrections

- **C1**: Clock A: endpoint-derived nominal (beta_n, alpha_n exact), B_fit about nominal at both LPT window ends, one-sided binary64 containment of beta, binary64 upper bounds for B_fit. Replaces centroid centre and equality on beta. Spec clock_a.
- **C10**: New consumer outputs expected in the final cohort (TOTAL FORCE, paired FORCE, bounded clock receipts for taut and slack, guide attachment, observation identity). Not present in any current bundle; extraction returns NOT_EMITTED. Spec new_consumer_outputs.
- **C11**: Protected custody: ProtectedReferenceIndex -> ProtectedReferenceCatalog -> objects with hash verification; EvaluationReceipt binds protected_reference = catalog_sha256. Spec protected_custody.
- **C2**: Slack refusal correspondence: producer SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED mapped to product CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED as a scientific correspondence; slack samples verified in SOURCE angle.csv; no vertical payload emitted. Spec refusal_table, cable.
- **C3**: Refusals judged per (code, scope) against an explicit per-case expectation table, no global whitelist. PROCESSING_STATE_UNSUPPORTED on product_automatic_analysis is correct for the spatial filtered FORCE label only. Spec refusal_table, cases[].expected_refusals.
- **C4**: Cable nominal: CABLE_NOMINAL_CLAMPED_POLAR_V1 with clamp only outside [0,pi] inside the uncertainty domain; zero sample exact by identity. Spec cable.
- **C5**: Cable interval model: L in [max(0, ell - q/2), ell + q]; theta within w = b + q_theta/2 capped to [0,pi]; corner products; zero sample [0,0]; consumer containment is one-sided soundness. Spec cable.
- **C6**: FORCE B thresholds from the producer noise model: independent post-filter per-sample noise, mean SD sigma/sqrt(n), total sqrt(2), peak and integral bounds, model-discrepancy allowance 0 with derivation. Spec force_b.
- **C7**: Supersession and identity are hard admission gates (REFUSED_ADMISSION): superseded attempts, pinned attempt and package ids, SOURCE manifest digest, one consumer revision and native build. Spec admission.
- **C8**: All applicable refusal scopes required, including the eight common scopes and SYSTEM_MECHANICS. Missing or unexpected pairs FAIL. Spec refusal_table.
- **C9**: Controlled release: full-record observation-domain A (no protected time) reported separately from the protected pre-release window (B) selected from the true physical release time. Spec windows.

## Item dispositions

Class A is observation domain. Class B is manufactured reference conformance. Every v2 disposition is withheld in this state: Phase A refuses admission because no bundle carries `isolation.json`, and Phase B is gated.

| class | case | quantity | v1 status | correction | v2 row | v2 status | note |
|---|---|---|---|---|---|---|---|
| A | guide_827b4359 | CLOCK_IDENT_A | FAIL | C1 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A |  |
| A | guide_827b4359 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | guide_827b4359 | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | guide_827b4359 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | guide_827b4359 | GUIDE_ATTACHMENT_DISPLACEMENT_A | NOT_EMITTED | C10 | GUIDE_ATTACHMENT_DISPLACEMENT_A | NOT_IN_V2_PHASE_A |  |
| A | jitter_9f0b6d0a | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | jitter_9f0b6d0a | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | jitter_9f0b6d0a | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | CLOCK_IDENT_A | FAIL | C1 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | FORCE_STATS_A | BLOCKED_PROTECTED_WINDOW | C9 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | CABLE_DZ_NOMINAL_A | BLOCKED_PROTECTED_WINDOW | C9 | CABLE_NOMINAL_CLAMPED_V1_A | NOT_IN_V2_PHASE_A |  |
| A | release_02b17a33 | CABLE_INTERVAL_SOUND_A | BLOCKED_PROTECTED_WINDOW | C9 | CABLE_INTERVAL_V2_A | NOT_IN_V2_PHASE_A |  |
| A | slack_bce24d2c | CLOCK_IDENT_A | NOT_EMITTED | C10 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A | No bounded clock receipt emitted by the consumer for this case; remains NOT_EMITTED until the new output (C10) exists. |
| A | slack_bce24d2c | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | slack_bce24d2c | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | slack_bce24d2c | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | slack_bce24d2c | CABLE_PROJECTION_WHOLE_RECORD | FAIL | C2 | CABLE_NO_VERTICAL_ON_REFUSAL_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_19759f46 | CLOCK_IDENT_A | FAIL | C1 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_19759f46 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_19759f46 | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_19759f46 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_bff17ec3 | CLOCK_IDENT_A | FAIL | C1 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_bff17ec3 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_bff17ec3 | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_bff17ec3 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_ea5349b7 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_ea5349b7 | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | spatial_ea5349b7 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | taut_bd2bd8c0 | CLOCK_IDENT_A | NOT_EMITTED | C10 | CLOCK_IDENT_A | NOT_IN_V2_PHASE_A | No bounded clock receipt emitted by the consumer for this case; remains NOT_EMITTED until the new output (C10) exists. |
| A | taut_bd2bd8c0 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | FORCE_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | taut_bd2bd8c0 | FORCE_STATS_A | NOT_EMITTED | C10 | FORCE_STATS_A | NOT_IN_V2_PHASE_A |  |
| A | taut_bd2bd8c0 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | C10 | LPT_SAMPLE_IDENTITY_A | NOT_IN_V2_PHASE_A |  |
| A | taut_bd2bd8c0 | CABLE_DZ_NOMINAL_A | FAIL | C4 | CABLE_NOMINAL_CLAMPED_V1_A | NOT_IN_V2_PHASE_A |  |
| B | guide_827b4359 | CLOCK_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | guide_827b4359 | EVENT_BRACKET_B | NOT_EMITTED |  | EVENT_BRACKET_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | jitter_9f0b6d0a | CLOCK_CONTAINMENT_B | NOT_APPLICABLE | C1 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | jitter_9f0b6d0a | EVENT_BRACKET_B | NOT_EMITTED |  | EVENT_BRACKET_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | release_02b17a33 | CLOCK_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | release_02b17a33 | CABLE_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CABLE_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | release_02b17a33 | FORCE_STATS_B_MODEL | BLOCKED_PROTECTED_REFERENCE | C11 | FORCE_STATS_B_MODEL | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | slack_bce24d2c | CLOCK_CONTAINMENT_B | NOT_EMITTED | C1 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_19759f46 | CLOCK_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_19759f46 | CABLE_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CABLE_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_19759f46 | FORCE_STATS_B_MODEL | BLOCKED_PROTECTED_REFERENCE | C11 | FORCE_STATS_B_MODEL | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_bff17ec3 | CLOCK_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_bff17ec3 | CABLE_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CABLE_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_bff17ec3 | FORCE_STATS_B_MODEL | BLOCKED_PROTECTED_REFERENCE | C11 | FORCE_STATS_B_MODEL | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_ea5349b7 | CLOCK_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_ea5349b7 | CABLE_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CABLE_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | spatial_ea5349b7 | FORCE_STATS_B_MODEL | BLOCKED_PROTECTED_REFERENCE | C11 | FORCE_STATS_B_MODEL | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | taut_bd2bd8c0 | CLOCK_CONTAINMENT_B | NOT_EMITTED | C1 | CLOCK_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | taut_bd2bd8c0 | CABLE_CONTAINMENT_B | BLOCKED_PROTECTED_REFERENCE | C11 | CABLE_CONTAINMENT_B | NOT_RUN_PROTECTED_PHASE_GATED | Protected phase not executed in prep; the v2 comparison is defined in the spec. |
| B | release_02b17a33 | REFUSAL_CODE_MATCH_B | FAIL | C3 | REFUSAL_TABLE_B | NOT_IN_V2_PHASE_A | phase A refusal table |
| B | slack_bce24d2c | REFUSAL_CODE_MATCH_B | FAIL | C2 | REFUSAL_TABLE_B | NOT_IN_V2_PHASE_A | phase A refusal table |
| B | spatial_19759f46 | REFUSAL_CODE_MATCH_B | FAIL | C3 | REFUSAL_TABLE_B | NOT_IN_V2_PHASE_A | phase A refusal table |
| B | spatial_bff17ec3 | REFUSAL_CODE_MATCH_B | FAIL | C3 | REFUSAL_TABLE_B | NOT_IN_V2_PHASE_A | phase A refusal table |
| B | spatial_ea5349b7 | REFUSAL_CODE_MATCH_B | FAIL | C3 | REFUSAL_TABLE_B | NOT_IN_V2_PHASE_A | phase A refusal table |

## Summary

- Items listed: 59. v2 statuses: NOT_IN_V2_PHASE_A 40, NOT_RUN_PROTECTED_PHASE_GATED 19.
- The v2 Phase A observation rows that were computed before the isolation requirement (commit d76a7eb) passed for the 6 v1 class A FAILs and the 5 v1 class B refusal FAILs. Those passes are NOT admitted: the admission gate now fails every cohort until the consumer writes isolation.json.
- The corrections are rule changes, not re-runs under the same rule. The lead should confirm each one before freezing.
- Class A NOT_EMITTED items stay NOT_EMITTED. The consumer bundles do not carry them.
- Class B rows are not run in prep. The normalizer is tested on synthetic protected-shaped inputs produced by the producer writer.

No protected reference was read to make any of these amendments.
