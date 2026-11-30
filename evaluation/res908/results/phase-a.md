# RES-908 Phase A (observation domain, class A) results

Spec `e347044aa6313377339506e3c78b087a173d9645e569e6776a45b299512b21ea` (verified canonical hash). Consumer binding: `SINGLE_INTEGRATED_HEAD`, consumer revision `17437d0078a1b64e47f39c0cd757beeba9435180`, native build `7394f18babed9396...`.

Supersession: all 8 in-scope attempts are not superseded in v1 or v2; the 5 spec-listed superseded attempts are present in the superseded index (v1, 5 entries; v2, 8 entries replacing the 60a16491 and c38474c8 attempts). Superseded index total: 13.

Status vocabulary: PASS / FAIL / NOT_EMITTED (the consumer bundle lacks the quantity) / BLOCKED_PROTECTED_WINDOW / NOT_APPLICABLE. Refusal rows are class B but need no protected data, so they are in this phase.

## Per-case summary

| case | quantity | class | status | expected (spec) | detail |
|---|---|---|---|---|---|
| guide_827b4359 | CLOCK_IDENT_A | A | **FAIL** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE | polygon_exact=True; beta_interval_exact=True; beta_interval_contains_exact=True; envelope_ok=False; margin_s=-5.179e-13; B_total_s=4.000e-06; envelope_s=4.000e-06 |
| guide_827b4359 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| guide_827b4359 | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: NOT_EMITTED (ref=2038.8); left.mean: consumer=463.363 ref=463.363 |diff|=1.471e-14 tol=6.376e-10 ok; left.peak: consumer=652.466 ref=652.466 |diff|=0.000e+00 tol=1.449e-13 ok; right.integral: NOT_EMITTED (ref=2060.39); right.mean: consumer=468.27 ref=468.27 |diff|=3.358e-15 tol=6.442e-10 ok; right.peak: consumer=659.18 ref=659.18 |diff|=0.000e+00 tol=1.464e-13 ok; total.integral: NOT_EMITTED (ref=4099.19); total.mean: NOT_EMITTED (ref=931.633); total.peak: NOT_EMITTED (ref=1309.81) |
| guide_827b4359 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| guide_827b4359 | GUIDE_ATTACHMENT_DISPLACEMENT_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE |  |
| guide_827b4359 | REFUSAL_CODE_MATCH_B | B | **PASS** | NO_REFUSAL_REQUIRED | unexpected_codes=[] |
| guide_827b4359 | ANALYTICAL_MECHANICS | B | **PASS** | TYPED_REFUSAL_OR_ADMITTED_EVIDENCE | typed_refusal_observed=True; mechanics_claims_emitted=[] |
| jitter_9f0b6d0a | CLOCK_IDENT_A | A | **PASS** | RECOMPUTE_ONLY_NO_COUPLED_MAP_EMITTED | reason=coupled map must not be emitted |
| jitter_9f0b6d0a | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| jitter_9f0b6d0a | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE_SAMPLE_DOMAIN | left.integral: NOT_EMITTED (ref=2038.83); left.mean: consumer=463.37 ref=463.37 |diff|=9.274e-15 tol=6.391e-10 ok; left.peak: consumer=653.992 ref=653.992 |diff|=0.000e+00 tol=1.452e-13 ok; right.integral: NOT_EMITTED (ref=2060.5); right.mean: consumer=468.295 ref=468.295 |diff|=3.177e-15 tol=6.442e-10 ok; right.peak: consumer=659.18 ref=659.18 |diff|=0.000e+00 tol=1.464e-13 ok; total.integral: NOT_EMITTED (ref=4099.33); total.mean: NOT_EMITTED (ref=931.666); total.peak: NOT_EMITTED (ref=1310.42) |
| jitter_9f0b6d0a | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| jitter_9f0b6d0a | REFUSAL_CODE_MATCH_B | B | **PASS** | REFUSED_WITH:UNBOUNDED_SAMPLE_JITTER_DECLARED | expected_code=UNBOUNDED_SAMPLE_JITTER_DECLARED; observed_codes=11 codes incl. ['MECHANICAL_OBSERVABILITY_INSUFFICIENT', 'SCOPE_NOT_ADMITTED', 'UNBOUNDED_SAMPLE_JITTER_DECLARED'] |
| release_02b17a33 | CLOCK_IDENT_A | A | **FAIL** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE | polygon_exact=True; beta_interval_exact=False; beta_interval_contains_exact=True; envelope_ok=True; margin_s=7.469e-12; B_total_s=4.000e-06; envelope_s=4.000e-06 |
| release_02b17a33 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| release_02b17a33 | FORCE_STATS_A | A | **BLOCKED_PROTECTED_WINDOW** | WITHIN_A_TOLERANCE | reason=pre-release window boundary needs the protected clock map |
| release_02b17a33 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| release_02b17a33 | CABLE_DZ_NOMINAL_A | A | **BLOCKED_PROTECTED_WINDOW** | SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE | reason=pre-release window boundary needs the protected clock map |
| release_02b17a33 | CABLE_INTERVAL_SOUND_A | A | **BLOCKED_PROTECTED_WINDOW** | INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL | reason=pre-release window boundary needs the protected clock map |
| release_02b17a33 | REFUSAL_CODE_MATCH_B | B | **FAIL** | NO_REFUSAL_REQUIRED_FOR_PRE_RELEASE | unexpected_codes=["PROCESSING_STATE_UNSUPPORTED"] |
| release_02b17a33 | POST_RELEASE_MECHANICS | B | **PASS** | TYPED_REFUSAL | typed_refusal_observed=True |
| slack_bce24d2c | CLOCK_IDENT_A | A | **NOT_EMITTED** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE |  |
| slack_bce24d2c | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| slack_bce24d2c | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: consumer=4295.69 ref=4295.69 |diff|=4.378e-13 tol=1.146e-08 ok; left.mean: consumer=715.895 ref=715.895 |diff|=5.179e-14 tol=1.432e-09 ok; left.peak: consumer=1074.83 ref=1074.83 |diff|=0.000e+00 tol=2.387e-13 ok; right.integral: consumer=4334.42 ref=4334.42 |diff|=4.229e-13 tol=1.155e-08 ok; right.mean: consumer=722.349 ref=722.349 |diff|=3.630e-14 tol=1.443e-09 ok; right.peak: consumer=1082.92 ref=1082.92 |diff|=0.000e+00 tol=2.405e-13 ok; total.integral: NOT_EMITTED (ref=8630.1); total.mean: consumer=1438.24 ref=1438.24 |diff|=8.809e-14 tol=2.871e-09 ok; total.peak: NOT_EMITTED (ref=2154.54) |
| slack_bce24d2c | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| slack_bce24d2c | CABLE_PROJECTION_WHOLE_RECORD | A | **FAIL** | WHOLE_RECORD_REFUSAL:SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED | code=CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED |
| slack_bce24d2c | REFUSAL_CODE_MATCH_B | B | **FAIL** | REFUSED_WITH:SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED | expected_code=SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED; observed_codes=12 codes incl. ['CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED', 'MECHANICAL_OBSERVABILITY_INSUFFICIENT', 'SCOPE_NOT_ADMITTED'] |
| spatial_19759f46 | CLOCK_IDENT_A | A | **FAIL** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE | polygon_exact=True; beta_interval_exact=False; beta_interval_contains_exact=True; envelope_ok=True; margin_s=7.469e-12; B_total_s=4.000e-06; envelope_s=4.000e-06 |
| spatial_19759f46 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_19759f46 | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: consumer=931.923 ref=931.923 |diff|=4.272e-15 tol=6.294e-10 ok; left.mean: consumer=465.959 ref=465.959 |diff|=2.594e-14 tol=2.108e-10 ok; left.peak: consumer=474.548 ref=474.548 |diff|=0.000e+00 tol=1.054e-13 ok; right.integral: consumer=931.909 ref=931.909 |diff|=4.221e-15 tol=6.295e-10 ok; right.mean: consumer=465.952 ref=465.952 |diff|=2.102e-15 tol=2.109e-10 ok; right.peak: consumer=474.701 ref=474.701 |diff|=0.000e+00 tol=1.054e-13 ok; total.integral: NOT_EMITTED (ref=1863.83); total.mean: consumer=931.911 ref=931.911 |diff|=3.301e-14 tol=4.218e-10 ok; total.peak: NOT_EMITTED (ref=949.249) |
| spatial_19759f46 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_19759f46 | CABLE_DZ_NOMINAL_A | A | **PASS** | SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE | max_abs_diff=2.612e-16; max_excess_over_tolerance=-1.228e-14 |
| spatial_19759f46 | CABLE_INTERVAL_SOUND_A | A | **PASS** | INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL | contained_fraction=1; max_excess_outside_interval_m=0.000e+00; width_min_median_max_m=[0.0, 0.0005748195466550589, 0.0005816539242491371] |
| spatial_19759f46 | REFUSAL_CODE_MATCH_B | B | **FAIL** | NO_REFUSAL_REQUIRED | unexpected_codes=["PROCESSING_STATE_UNSUPPORTED"] |
| spatial_bff17ec3 | CLOCK_IDENT_A | A | **FAIL** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE | polygon_exact=True; beta_interval_exact=False; beta_interval_contains_exact=True; envelope_ok=True; margin_s=7.469e-12; B_total_s=4.000e-06; envelope_s=4.000e-06 |
| spatial_bff17ec3 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_bff17ec3 | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: consumer=931.908 ref=931.908 |diff|=4.726e-15 tol=6.294e-10 ok; left.mean: consumer=465.951 ref=465.951 |diff|=6.789e-15 tol=2.108e-10 ok; left.peak: consumer=474.548 ref=474.548 |diff|=0.000e+00 tol=1.054e-13 ok; right.integral: consumer=931.895 ref=931.895 |diff|=4.665e-15 tol=6.295e-10 ok; right.mean: consumer=465.945 ref=465.945 |diff|=1.989e-16 tol=2.109e-10 ok; right.peak: consumer=474.701 ref=474.701 |diff|=0.000e+00 tol=1.054e-13 ok; total.integral: NOT_EMITTED (ref=1863.8); total.mean: consumer=931.896 ref=931.896 |diff|=6.591e-15 tol=4.218e-10 ok; total.peak: NOT_EMITTED (ref=949.249) |
| spatial_bff17ec3 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_bff17ec3 | CABLE_DZ_NOMINAL_A | A | **PASS** | SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE | max_abs_diff=2.581e-16; max_excess_over_tolerance=-1.227e-14 |
| spatial_bff17ec3 | CABLE_INTERVAL_SOUND_A | A | **PASS** | INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL | contained_fraction=1; max_excess_outside_interval_m=0.000e+00; width_min_median_max_m=[0.0, 0.0005751049860935887, 0.0005870652449440079] |
| spatial_bff17ec3 | REFUSAL_CODE_MATCH_B | B | **FAIL** | NO_REFUSAL_REQUIRED | unexpected_codes=["PROCESSING_STATE_UNSUPPORTED"] |
| spatial_ea5349b7 | CLOCK_IDENT_A | A | **PASS** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE | polygon_exact=True; beta_interval_exact=True; beta_interval_contains_exact=True; envelope_ok=True; margin_s=4.977e-11; B_total_s=4.000e-06; envelope_s=4.000e-06 |
| spatial_ea5349b7 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_ea5349b7 | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: consumer=139.756 ref=139.756 |diff|=9.450e-15 tol=1.428e-11 ok; left.mean: consumer=465.834 ref=465.834 |diff|=1.152e-14 tol=3.172e-11 ok; left.peak: consumer=474.548 ref=474.548 |diff|=0.000e+00 tol=1.054e-13 ok; right.integral: consumer=139.77 ref=139.77 |diff|=9.437e-15 tol=1.429e-11 ok; right.mean: consumer=465.882 ref=465.882 |diff|=2.474e-14 tol=3.173e-11 ok; right.peak: consumer=474.701 ref=474.701 |diff|=0.000e+00 tol=1.054e-13 ok; total.integral: NOT_EMITTED (ref=279.525); total.mean: consumer=931.716 ref=931.716 |diff|=1.322e-14 tol=6.344e-11 ok; total.peak: NOT_EMITTED (ref=949.249) |
| spatial_ea5349b7 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| spatial_ea5349b7 | CABLE_DZ_NOMINAL_A | A | **PASS** | SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE | max_abs_diff=2.517e-16; max_excess_over_tolerance=-1.228e-14 |
| spatial_ea5349b7 | CABLE_INTERVAL_SOUND_A | A | **PASS** | INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL | contained_fraction=1; max_excess_outside_interval_m=0.000e+00; width_min_median_max_m=[0.0, 0.0005733416402033954, 0.0005742725453734555] |
| spatial_ea5349b7 | REFUSAL_CODE_MATCH_B | B | **FAIL** | NO_REFUSAL_REQUIRED | unexpected_codes=["PROCESSING_STATE_UNSUPPORTED"] |
| taut_bd2bd8c0 | CLOCK_IDENT_A | A | **NOT_EMITTED** | ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE |  |
| taut_bd2bd8c0 | FORCE_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| taut_bd2bd8c0 | FORCE_STATS_A | A | **NOT_EMITTED** | WITHIN_A_TOLERANCE | left.integral: consumer=4295.69 ref=4295.69 |diff|=4.378e-13 tol=1.146e-08 ok; left.mean: consumer=715.895 ref=715.895 |diff|=5.179e-14 tol=1.432e-09 ok; left.peak: consumer=1074.83 ref=1074.83 |diff|=0.000e+00 tol=2.387e-13 ok; right.integral: consumer=4334.42 ref=4334.42 |diff|=4.229e-13 tol=1.155e-08 ok; right.mean: consumer=722.349 ref=722.349 |diff|=3.630e-14 tol=1.443e-09 ok; right.peak: consumer=1082.92 ref=1082.92 |diff|=0.000e+00 tol=2.405e-13 ok; total.integral: NOT_EMITTED (ref=8630.1); total.mean: consumer=1438.24 ref=1438.24 |diff|=8.809e-14 tol=2.871e-09 ok; total.peak: NOT_EMITTED (ref=2154.54) |
| taut_bd2bd8c0 | LPT_SAMPLE_IDENTITY_A | A | **NOT_EMITTED** | EXACT_SOURCE_VALUES |  |
| taut_bd2bd8c0 | CABLE_DZ_NOMINAL_A | A | **FAIL** | SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE | max_abs_diff=2.794e-08; max_excess_over_tolerance=2.794e-08 |
| taut_bd2bd8c0 | CABLE_INTERVAL_SOUND_A | A | **PASS** | INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL | contained_fraction=1; max_excess_outside_interval_m=0.000e+00; width_min_median_max_m=[0.0, 0.00032095643105828353, 0.0003753571758580154] |
| taut_bd2bd8c0 | REFUSAL_CODE_MATCH_B | B | **PASS** | NO_REFUSAL_REQUIRED | unexpected_codes=[] |
| taut_bd2bd8c0 | COM_3D_POWER | B | **PASS** | TYPED_REFUSAL | scope_refusals_observed=["BAR_COM", "COUPLED_MECHANICS", "IMPACT_PEAK", "PEAK_RFD", "POWER", "SYSTEM_COM", "TRAJECTORY_3D", "TRANSIENT_BANDWIDTH"] |

## Tolerances applied (frozen spec, unchanged)

- T_A_SAMPLE exact (no samples emitted: NOT_EMITTED). T_A_MEAN 2nU max|x|; T_A_PEAK 2U max|x|; T_A_INTEGRAL (n+2)U sum|tau| + 2nU T_max max|x|.
- T_A_CLOCK: polygon vertices and beta bounds compared exactly; B_total + 16u max(1,|x|,|y|) >= max envelope over LPT edge range (envelope about own centroid).
- T_A_CABLE_NOMINAL: 4e-15(L_i+L_0) + 4u|dz_ref|; T_A_CABLE_INTERVAL: containment with 4e-15(L_i+L_0) + 4u max(|lo|,|hi|).
- T_A_GUIDE_ATTACHMENT: 4u(|d_i|+|d_0|) (no guide attachment array emitted: NOT_EMITTED).

## Diagnosed FAILs (no tolerance or spec change)

- **Clock envelope, guide (827b4359)**: polygon and beta bounds match exactly. The consumer bound is computed about its own nominal centre (nominal beta differs from the independent centroid by about 8e-13), and the spec uses the centroid. Margin is -5.2e-13 s against slack 7.8e-15 s. The consumer B_total equals its own B_fit about nominal exactly at the window ends, so this is a centre-convention difference, not a soundness failure. Lead decision needed.
- **Clock beta bound, spatial 19759f46, bff17ec3 and release 02b17a33**: beta_interval_contains_exact is True in all three (the consumer rounds the upper bound outward by 1 ulp). The spec's "exact" check needs num/den strings, but the bundle stores binary64, so strict equality fails by 1 ulp (sound, outward). Lead decision needed on representation.
- **Cable nominal, taut (bd2bd8c0)**: max deviation 2.79e-8 m against tolerance about 1e-14 m. Cause: the consumer's native projection clamps the inclination to [0, pi] for the nominal (`cable_polar_projection.cpp`, ML-997 review m1). 892 of 6000 samples have negative inclination; the spatial and slack cases have none. A diagnostic reference with the same clamp matches all 6000 samples to 1.2e-16 m (diagnostic only, not used for the verdict). The frozen reference does not model the clamp.
- **Slack code (bce24d2c)**: the consumer emits `CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED`; the spec and producer use `SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED`. The refusal is semantically correct (2272 slack samples) but the code string differs, so the exact-match rule fails.
- **Refusal PROCESSING_STATE_UNSUPPORTED (spatial x4 and release)**: the consumer's numerical analysis product refuses because the spatial force source declares no processing state. Force observations are still emitted. Under the spec's NO_REFUSAL_REQUIRED rule this is an unexpected refusal.

## Evaluator defects fixed in this phase (documented)

1. **Zero-sample interval (all cable cases)**: the independent per-sample enclosure treated L_0 and theta_0 as unrelated at i=0 and reported [-w, w]. The exact model is {0}. Before the fix, CABLE_INTERVAL_SOUND_A failed for taut and the spatial cases with one violating sample each (index 0, excess about 5.0e-5 m). After the fix all four pass with containment 1.0. The spec formula is unchanged; the reference now follows dz_0 = 0.
2. **Polygon vertex order**: the consumer stores vertices as (beta, alpha) (`bounded_affine_clock.py`: `for beta, alpha in self.polygon`). With the corrected mapping, polygon equality holds exactly in all 5 emitted clocks. Before the fix, every clock failed on polygon_exact.
3. **Status for absent output**: absent quantities now report NOT_EMITTED instead of NOT_IMPLEMENTED; a per-metric missing total did not crash the force comparison.

