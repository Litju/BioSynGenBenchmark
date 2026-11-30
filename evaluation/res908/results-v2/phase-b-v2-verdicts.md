# RES-908 v2 Phase B verdicts (committed, verdict-only)

Rules digest `0fb838a8a6ac7571441f5e590f8ecd2343db6e89a226235e47888e1bc6a777ea`; pins `68dc80e1cff4f32d07bbcde317d74d4ade428dde941e94b7a19633e370179908`; gate PASSED; admission ADMITTED; producer binding BOUND.

Case verdicts: FAIL 1, INCOMPLETE 3, PASS 4.

| case | verdict | applicable rows | not-pass rows | limitations |
|---|---|---|---|---|
| guide_827b4359 | INCOMPLETE | 17 | EVENT_BRACKET_B:NOT_EMITTED | CABLE_CONTAINMENT_B:NOT_APPLICABLE, FORCE_STATS_B_MODEL:MODEL_DOMAIN_MISMATCH_NOT_COMPARED |
| jitter_9f0b6d0a | INCOMPLETE | 15 | EVENT_BRACKET_B:NOT_EMITTED | CABLE_CONTAINMENT_B:NOT_APPLICABLE, CLOCK_CONTAINMENT_B:NOT_APPLICABLE, FORCE_STATS_B_MODEL:MODEL_DOMAIN_MISMATCH_NOT_COMPARED |
| release_02b17a33 | INCOMPLETE | 28 | FORCE_STATS_B_PRE_RELEASE:NOT_EMITTED | CABLE_CONTAINMENT_B:NOT_APPLICABLE, EVENT_BRACKET_B:NOT_APPLICABLE |
| slack_bce24d2c | FAIL | 17 | SLACK_EVIDENCE_A:FAIL | CABLE_CONTAINMENT_B:NOT_APPLICABLE, EVENT_BRACKET_B:NOT_WRITTEN, FORCE_STATS_B_MODEL:MODEL_DOMAIN_MISMATCH_NOT_COMPARED |
| spatial_19759f46 | PASS | 27 | - | EVENT_BRACKET_B:NOT_APPLICABLE |
| spatial_bff17ec3 | PASS | 27 | - | EVENT_BRACKET_B:NOT_APPLICABLE |
| spatial_ea5349b7 | PASS | 27 | - | EVENT_BRACKET_B:NOT_APPLICABLE |
| taut_bd2bd8c0 | PASS | 18 | - | EVENT_BRACKET_B:NOT_WRITTEN, FORCE_STATS_B_MODEL:MODEL_DOMAIN_MISMATCH_NOT_COMPARED |

Annotation on slack_bce24d2c: **RULE_DEFECT_PENDING_OWNER_ADJUDICATION** (row SLACK_EVIDENCE_A). The FAIL is the frozen verdict; the annotation only records the conflict.
Clauses: cable.slack_refusal: the product code CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED is the only accepted slack projection refusal; DIAGNOSTICS/slack_refusal.json is digest-verified and must name that code; refusal_table.slack_correspondence: {"meaning":"a sample has spool excess above q/2, so no vertical interval or height is emitted","producer_code":"SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED","product_code":"CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED"}.
Scientific checks that pass: no vertical payload emitted (CABLE_NO_VERTICAL_ON_REFUSAL_A PASS); product refusal CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED emitted; refusal set equal to the expectation (REFUSAL_TABLE_B PASS); observed slack=1 samples in SOURCE angle.csv: 2272; producer-to-product correspondence recorded (refusal_table.slack_correspondence).

Row status counts by class: {"A": {"FAIL": 1, "PASS": 116}, "B": {"MODEL_DOMAIN_MISMATCH_NOT_COMPARED": 4, "NOT_APPLICABLE": 9, "NOT_EMITTED": 3, "NOT_WRITTEN": 2, "PASS": 56}}.

## Blindness

The guide (827b4359) clock B comparison is not blind with respect to producer clock parameters. The public SOURCE manifests of the planar packages contain producer drift and offset parameters (synchronization.stream_mappings.{force,lpt}.offset_s and drift_scale), and the planar operator_notes contain the front-end noise_sd and filter cutoff. The consumer does not see these after projection 1.2, per the lead's statement, but they remain in the public packages. Not a blind benchmark.

## Known development controls

The eight packages are known development controls of manufactured producer models. They are not a blind benchmark, population validation, biological validation, real paired force/LPT validation, or physical/measurement (C2+) evidence.

Claim ceiling: C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY. Any case that is not PASS is C0.
