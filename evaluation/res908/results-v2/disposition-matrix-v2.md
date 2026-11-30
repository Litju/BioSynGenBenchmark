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

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
| GUIDE_ATTACHMENT_DISPLACEMENT_A | A | guide attachment displacement d_i - d_0 | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_GUIDE_ATTACHMENT | NOT_EMITTED | - | consumer emits no LPT displacement array for the guide |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_EMITTED | - | consumer emits no candidate brackets for the guide |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## jitter_9f0b6d0a

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | NOT_APPLICABLE | - | no coupled map by design (unbounded jitter refusal) |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_EMITTED | - | consumer emits no candidate brackets for the guide |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## release_02b17a33

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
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

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
| CABLE_NO_VERTICAL_ON_REFUSAL_A | A | slack refusal: no vertical payload emitted | public DIAGNOSTICS and refusal records (digest-verified) | EXACT | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| SLACK_EVIDENCE_A | A | DIAGNOSTICS slack refusal evidence (digest-verified) | public DIAGNOSTICS and refusal records (digest-verified) | EXACT | FAIL | - | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | NOT_APPLICABLE | - | no vertical payload for this kind, or the release verdict uses the pre-release row |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_WRITTEN | - | no candidate events normalized for cable packages (producer labels them generator-model reference) |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |

## spatial_19759f46

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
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

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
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

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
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

Verdict **INCOMPLETE** (PROTECTED_CASE_INCOMPLETE). Claim ceiling C0 (not PASS), spec ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY.

| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |
|---|---|---|---|---|---|---|---|
| CLOCK_IDENT_A | A | LPT->FORCE relative clock map from device-native capture edges (observation domain) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CLOCK_V2 | PASS | - | - |
| OBSERVATION_IDENTITY_A | A | SOURCE stream identity (sample_index, gaps, canonical binary64 hashes) | references_v2.sample_identity_record recomputed from SOURCE | T_A_IDENTITY_RECORD | NOT_EMITTED | - | observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict) |
| FORCE_SAMPLE_IDENTITY_A | A | raw FORCE samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw FORCE sample arrays |
| FORCE_STATS_A.left.integral | A | observation-domain FORCE integral (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.left.mean | A | observation-domain FORCE mean (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.left.peak | A | observation-domain FORCE peak (left) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.right.integral | A | observation-domain FORCE integral (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.right.mean | A | observation-domain FORCE mean (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.right.peak | A | observation-domain FORCE peak (right) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| FORCE_STATS_A.total.integral | A | observation-domain FORCE integral (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_INTEGRAL | PASS | - | - |
| FORCE_STATS_A.total.mean | A | observation-domain FORCE mean (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_MEAN | PASS | - | - |
| FORCE_STATS_A.total.peak | A | observation-domain FORCE peak (total) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_PEAK | PASS | - | - |
| LPT_SAMPLE_IDENTITY_A | A | raw LPT samples as emitted by the consumer | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_SAMPLE | NOT_EMITTED | - | consumer bundles carry no raw LPT sample arrays |
| CABLE_NOMINAL_CLAMPED_V1_A | A | vertical attachment displacement, nominal (clamped polar estimator V1) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_NOMINAL_CLAMPED_V1 | PASS | - | - |
| CABLE_INTERVAL_V2_A | A | vertical attachment displacement, sound interval (approved model) | independent exact-rational reference (references, references_v2) from public SOURCE | T_A_CABLE_INTERVAL_V2 | PASS | - | - |
| REFUSAL_TABLE_B | B | (code, scope) refusal set against the explicit expectation table | explicit expectation table (spec cases.expected_refusals) | EXACT | PASS | PASS | - |
| CABLE_CONTAINMENT_B | B | protected attachment vertical displacement containment (full record) | protected normalized reference (truth_normalizer 1.1) | T_B_PROJECTION | PASS | - | - |
| CLOCK_CONTAINMENT_B | B | consumer relative map vs TRUE relative map from protected clocks (relative, not SI time) | protected normalized reference (truth_normalizer 1.1) | T_B_CLOCK | PASS | - | - |
| EVENT_BRACKET_B | B | guide candidate event brackets | protected reference events (guide only) | T_B_EVENT | NOT_WRITTEN | - | no candidate events normalized for cable packages (producer labels them generator-model reference) |
| FORCE_STATS_B_MODEL | B | FORCE_STATS_B_MODEL | MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1 | NONE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - | planar instrument chain not reproducible from truth alone |
