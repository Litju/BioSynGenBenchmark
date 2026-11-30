# RES-908 v2 disposition matrix

Rules digest `0fb838a8a6ac7571441f5e590f8ecd2343db6e89a226235e47888e1bc6a777ea` (rules 2.0.1). Pins `68dc80e1cff4f32d07bbcde317d74d4ade428dde941e94b7a19633e370179908`. Admission ADMITTED, producer binding BOUND, protected gate PASSED.
Verdicts are per case: PASS only if every applicable row passes. Limitations are listed and never counted as PASS.

Refusal correctness: REFUSAL_TABLE_B compares the emitted (code, scope) pairs with the explicit expectation table (EXACT).

## Blindness

The guide (827b4359) clock B comparison is not blind with respect to producer clock parameters. The public SOURCE manifests of the planar packages contain producer drift and offset parameters (synchronization.stream_mappings.{force,lpt}.offset_s and drift_scale), and the planar operator_notes contain the front-end noise_sd and filter cutoff. The consumer does not see these after projection 1.2, per the lead's statement, but they remain in the public packages. Not a blind benchmark.

## Known development controls

The eight packages are known development controls of manufactured producer models. They are not a blind benchmark, population validation, biological validation, real paired force/LPT validation, or physical/measurement (C2+) evidence.

## guide_827b4359

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-guide_827b4359-2b88c2b6ccd9-r2-cd4b62a482e8`; receipt sha256 `1b90350a1c67e380c536d7aac526694720f1bc90108ee54ac23af917d568e8d7`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| GUIDE_ATTACHMENT_DISPLACEMENT_A | A | guide attachment displacement d_i - d_0 | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_GUIDE_ATTACHMENT | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_EMITTED | - | consumer emits no candidate brackets for the guide |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## jitter_9f0b6d0a

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-jitter_9f0b6d0a-2b88c2b6ccd9-r2-95b82487340f`; receipt sha256 `50d60246f25a5f992115cb21b3797c740c68e8c0e9992b15fa32810fc8291d62`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | NOT_APPLICABLE | - | no coupled map by design (unbounded jitter refusal) |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_EMITTED | - | consumer emits no candidate brackets for the guide |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## release_02b17a33

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-release_02b17a33-2b88c2b6ccd9-r2-493c748a6185`; receipt sha256 `405483ce5b3dbe1ca0d63afdd2e2031dfed9eea1163e358c6d915ab2e320ee5d`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CABLE_CONTAINMENT_B_PRE_RELEASE | B | protected attachment vertical displacement containment (pre-release window, release verdict) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_APPLICABLE | - | no event reference for spatial packages (comparability table) |
| FORCE_STATS_B_MODEL.left.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_PRE_RELEASE | B | pre-release FORCE window statistics | protected normalized reference (truth_normalizer 1.1) | T_B_FORCE_MEAN_STAT | NOT_EMITTED | - | consumer emits full-window statistics only |

## slack_bce24d2c

Verdict **FAIL** (PROTECTED_CASE_FAIL). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-slack_bce24d2c-2b88c2b6ccd9-r2-08d554869f0e`; receipt sha256 `8c11f8d64628924d03a849ede9df752f3baf1e807967d3fa784eb54519c008c5`; readback READBACK_VERIFIED.

**Annotation RULE_DEFECT_PENDING_OWNER_ADJUDICATION** on SLACK_EVIDENCE_A: the frozen FAIL is kept, and the case verdict is not changed by the annotation.

Clauses in conflict:
- cable.slack_refusal: the product code CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED is the only accepted slack projection refusal; DIAGNOSTICS/slack_refusal.json is digest-verified and must name that code
- refusal_table.slack_correspondence: {"meaning":"a sample has spool excess above q/2, so no vertical interval or height is emitted","producer_code":"SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED","product_code":"CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED"}

Scientific checks that pass:
- no vertical payload emitted (CABLE_NO_VERTICAL_ON_REFUSAL_A PASS)
- product refusal CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED emitted; refusal set equal to the expectation (REFUSAL_TABLE_B PASS)
- observed slack=1 samples in SOURCE angle.csv: 2272
- producer-to-product correspondence recorded (refusal_table.slack_correspondence)

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NO_VERTICAL_ON_REFUSAL_A | A | slack refusal: no vertical payload emitted | public DIAGNOSTICS and refusal records (digest-verified) | EXACT | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| SLACK_EVIDENCE_A | A | DIAGNOSTICS slack refusal evidence (digest-verified) | public DIAGNOSTICS and refusal records (digest-verified) | EXACT | FAIL | - | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_WRITTEN | - | no candidate events normalized for cable packages (producer labels them generator-model reference) |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## spatial_19759f46

Verdict **PASS** (PROTECTED_CASE_PASS). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-spatial_19759f46-2b88c2b6ccd9-r2-27ef08e352ef`; receipt sha256 `3d61f787a10e3031b6bccd3c674514b97f93f807b3ab3d1baa868fd1b742c1ac`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_APPLICABLE | - | no event reference for spatial packages (comparability table) |
| FORCE_STATS_B_MODEL.left.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |

## spatial_bff17ec3

Verdict **PASS** (PROTECTED_CASE_PASS). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-spatial_bff17ec3-2b88c2b6ccd9-r2-8cc582218389`; receipt sha256 `56e955c20b5fc63899b82e738a05d1fcac1c873a59b808477ce1f48fc689f405`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_APPLICABLE | - | no event reference for spatial packages (comparability table) |
| FORCE_STATS_B_MODEL.left.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |

## spatial_ea5349b7

Verdict **PASS** (PROTECTED_CASE_PASS). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-spatial_ea5349b7-2b88c2b6ccd9-r2-00643212c4f9`; receipt sha256 `f4bb571c311d20c8a2482ad58f21aa22947908547afdcaf8b2eaad1f9f4419c6`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_APPLICABLE | - | no event reference for spatial packages (comparability table) |
| FORCE_STATS_B_MODEL.left.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.left.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (left) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.right.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (right) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.integral | B | MODEL_REFERENCE_NOISELESS_V1 FORCE integral (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_INTEGRAL_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.mean | B | MODEL_REFERENCE_NOISELESS_V1 FORCE mean (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_MEAN_STAT | PASS | - | - |
| FORCE_STATS_B_MODEL.total.peak | B | MODEL_REFERENCE_NOISELESS_V1 FORCE peak (total) | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | T_B_FORCE_PEAK_STAT | PASS | - | - |

## taut_bd2bd8c0

Verdict **PASS** (PROTECTED_CASE_PASS). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.
Execution `res908v2-taut_bd2bd8c0-2b88c2b6ccd9-r2-7705d350c730`; receipt sha256 `4032148fd1a744e9543babfed76bb1fa41c3d79d59ecfe5e7826787a0c4f2e7f`; readback READBACK_VERIFIED.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | PASS | - | - |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | PASS | - | - |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_WRITTEN | - | no candidate events normalized for cable packages (producer labels them generator-model reference) |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |
