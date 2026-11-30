"""Generate evaluation/res908/spec-v2.json and spec-v2.sha256 (RES908-EVALUATION-SPEC-2.0).

Reads spec-v1.json (read-only) for public identity fields: packages, SOURCE digests, capture
evidence, dataset digests. Reads the public SUPERSESSION index files for their digests only.
Never opens TRUTH, protected/, or any reference file. Run:
    python -m evaluation.res908.make_spec_v2   (from the worktree root)
"""

import hashlib
import json
from pathlib import Path

from . import evaluate as E
from . import references_v2 as V
from . import truth_normalizer as TN
from . import model_reference as MR

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
V1_PATH = HERE / "spec-v1.json"
V2_PATH = HERE / "spec-v2.json"
V2_HASH_PATH = HERE / "spec-v2.sha256"
LAKE_ROOT = "E:/Data/Lake/Biomechanics"

# Consumer attempts of the single integrated head 17437d00 (results/disposition-matrix.md).
PINNED_ATTEMPTS = {
    "827b4359": "plate2bar-68b937d411bd-17437d00-2a86e2946802",
    "9f0b6d0a": "plate2bar-775d6ccc9310-17437d00-a6c7d469f24f",
    "bce24d2c": "plate2bar-1bafa0c37939-17437d00-7c23481943e1",
    "bd2bd8c0": "plate2bar-6b9df927a286-17437d00-bcd7fb8870e8",
    "ea5349b7": "plate2bar-e226e5f3ab4e-17437d00-28b356818851",
    "bff17ec3": "plate2bar-e80210d1da95-17437d00-041ca2e1e01b",
    "19759f46": "plate2bar-bf0047ed8081-17437d00-4b59fa6017c3",
    "02b17a33": "plate2bar-73ce66cf8b20-17437d00-073a1e0b11b9",
}
CONSUMER_REVISION = "17437d0078a1b64e47f39c0cd757beeba9435180"
PILOT_CONFIG = REPO_ROOT / "docs/i3/RES524_PILOT_CONFIG.json"
PROTOCOL_EVIDENCE = {
    "guide_827b4359": {"protocol": "guided_vertical", "trial_id": "trial-00000524-0000",
                       "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[0] (seed 524, index 0)"},
    "jitter_9f0b6d0a": {"protocol": "guided_vertical", "trial_id": "trial-00000524-0002",
                        "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[2] (seed 524, index 2, jitter_sd_s 5e-6)"},
    "taut_bd2bd8c0": {"protocol": "deadlift", "trial_id": "trial-00000524-0001",
                      "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[1] (seed 524, index 1)"},
    "slack_bce24d2c": {"protocol": "deadlift", "trial_id": "trial-00000525-0000",
                       "evidence": "scripts/execute_res524_pilot.py:22-23 SLACK (seed 525, --protocol deadlift)"},
    "spatial_ea5349b7": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "trial_id": "case-ea5349b7",
                 "evidence": "scripts/export_spatial_hold_observations.py (no paired protocol)"},
    "spatial_bff17ec3": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "trial_id": "case-bff17ec3",
                 "evidence": "scripts/export_spatial_hold_observations.py (no paired protocol)"},
    "spatial_19759f46": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "trial_id": "case-19759f46",
                 "evidence": "scripts/export_spatial_hold_observations.py (no paired protocol)"},
    "release_02b17a33": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "trial_id": "case-02b17a33",
                 "evidence": "scripts/export_spatial_hold_observations.py (no paired protocol)"},
}
SUPERSESSION_DIR = Path(LAKE_ROOT) / "results/plate2bar/SUPERSESSION"


PENDING = "PENDING_PUBLICATION"
# Steward catalog field producer_revision (design authority: 9732c84 for the four RES-524 planar packages,
# 2553b36 for the RES-840 spatial replay). Recorded as evidence, not used as a consumer pin.
PRODUCER_REVISION_BY_KIND = {
    "PLANAR_CONSTRAINED_GUIDE": "9732c84", "PLANAR_CONSTRAINED_GUIDE_JITTER": "9732c84",
    "PLANAR_CABLE_TAUT": "9732c84", "PLANAR_CABLE_SLACK": "9732c84",
    "SPATIAL_HOLD": "2553b36", "SPATIAL_RELEASE": "2553b36",
}


def _case_flags(case):
    kind = case["kind"]
    return dict(spatial=kind in ("SPATIAL_HOLD", "SPATIAL_RELEASE"),
                jitter=kind == "PLANAR_CONSTRAINED_GUIDE_JITTER",
                slack=kind == "PLANAR_CABLE_SLACK")


TOLERANCES_V2 = {
    "EXACT": {"applies_to": "refusal codes and pairs, dispositions, identities, admission pins",
              "formula": "string equality"},
    "T_A_CLOCK_V2": {
        "applies_to": "A CLOCK_IDENT_A: endpoint nominal, polygon, beta interval, B_fit and B_total components",
        "derivation": "nominal, polygon vertices and the beta interval are exact rationals from the binary64 capture edges, so they are compared exactly. Consumer binary64 B_fit and B_total are upper bounds rounded toward +inf; allowance 16u relative above exact. The beta binary64 interval may be wider than exact and must contain it. The relative map is not physical SI time.",
        "formula": "nominal_alpha, nominal_beta: num/den exact equality with endpoint-derived values; polygon vertex set (beta, alpha) num/den exact equality; beta: num/den exact equality, or binary64 pair with lo <= beta_min and hi >= beta_max; for each window end e in {lo, hi}: B_fit_exact(e) <= B_fit_c(e) <= B_fit_exact(e)(1+16u) + 2^-1022, and B_total_c(e)(1+16u) >= B_fit_c + B_model_c + B_sample_c + B_num_c; max_bound_s == max(B_total_c(lo), B_total_c(hi)); declared window inside the SOURCE LPT time range"},
    "T_A_CABLE_NOMINAL_CLAMPED_V1": {
        "applies_to": "A CABLE_NOMINAL_CLAMPED_POLAR_V1 dz_i = L_i cos(clamp(theta_i,0,pi)) - L_0 cos(clamp(theta_0,0,pi))",
        "derivation": "cosine in binary64 has error <= 2u; product and subtraction add about 3u per term; exact enclosure midpoints have error below 2^-79. The clamp to PI_HI changes cos by under 1e-28.",
        "formula": "|dz_c - dz_r| <= 4e-15*(L_i + L_0) + 4*u*|dz_r| per sample; zero sample exactly 0 with interval [0,0]"},
    "T_A_CABLE_INTERVAL_V2": {
        "applies_to": "A CABLE_INTERVAL, approved model L in [max(0, ell - q/2), ell + q], theta window [max(0, th-w), min(pi, th+w)]",
        "derivation": "containment is one-sided (soundness). Narrower-than-exact consumer intervals fail; wider intervals pass and are reported as width ratio.",
        "formula": "lo_c <= lo_r + tol and hi_c >= hi_r - tol, tol = 4e-15*(L_i+L_0) + 4*u*max(|lo_r|,|hi_r|)"},
    "T_A_GUIDE_ATTACHMENT": {"applies_to": "A GUIDE_ATTACHMENT_DISPLACEMENT, d_i - d_0 (frame UP)",
                             "derivation": "one subtraction with rounding u|result|; factor 4 is margin.",
                             "formula": "|d_c - (d_src_i - d_src_0)| <= 4*u*(|d_src_i| + |d_src_0|)"},
    "T_A_MEAN": {"applies_to": "A FORCE_STATS mean per channel (left, right, total)",
                 "derivation": "naive binary64 summation of n terms gives at most n^2 u max|x| before division by n.",
                 "formula": "|mean_c - mean_r| <= 2*n*u*max_i|x_i|"},
    "T_A_PEAK": {"applies_to": "A FORCE_STATS peak = max_i |x_i|", "derivation": "each consumer sample is within u|x_i| of exact; max is 1-Lipschitz in sup norm.",
                 "formula": "|peak_c - peak_r| <= 2*u*max_i|x_i|"},
    "T_A_INTEGRAL": {"applies_to": "A FORCE_STATS trapezoid integral on native timebase, N s",
                     "derivation": "summation rounding of n+2 operations; dt representation error 2u*T_max per term.",
                     "formula": "|I_c - I_r| <= (n+2)*u*sum_k|tau_k| + 2*n*u*T_max*max|x|, tau_k = dt_k*(x_k+x_{k+1})/2"},
    "T_A_SAMPLE": {"applies_to": "A raw sample identity FORCE and LPT", "derivation": "pass-through of stored values.",
                   "formula": "exact equality of binary64 values parsed from the SOURCE CSV text"},
    "T_A_IDENTITY_RECORD": {"applies_to": "A observation identity records recomputed from SOURCE",
                            "formula": "sample_index first/last/count and gap count exact; canonical binary64 SHA-256 of time and channel columns exact (canonical_binary64_sha256 reimplemented from plate2bar serialization.py)"},
    "T_B_CLOCK": {"applies_to": "B CLOCK_CONTAINMENT: consumer relative map vs TRUE relative map (protected)",
                  "derivation": "the protected device clocks define the true relative LPT->FORCE map. The verdict uses the relative map only; physical-time comparison is INFORMATIONAL_NOT_CLAIMED.",
                  "formula": "for every LPT native sample x in the declared window: y_true(x) = oF + rF*(x - oL)/rL, rate r = 1 + drift_ppm*1e-6; require |(alpha_c + beta_c*x) - y_true(x)| <= B_total_c, exact Fraction arithmetic, no inflation"},
    "T_B_FORCE_MEAN_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL mean, per plate and total, against MODEL_REFERENCE_NOISELESS_V1 (spatial only)",
        "derivation": "STATISTICAL. Producer noise is independent per sample and per channel after the filter, so the mean of n samples has SD sigma/sqrt(n); the two plates are independent, so the total has sqrt(sL^2+sR^2). Quantization is round-to-nearest, at most step/2 per sample and channel. Model-discrepancy allowance is 0 because both sides use the same model. Labelled STATISTICAL; k = 4.",
        "formula": "|mean_c - mean_model| <= 4*sigma_eff/sqrt(n) + step_eff/2 + 0; left/right: sigma_eff = sigma, step_eff = step; total: sigma_eff = sqrt(sL^2+sR^2), step_eff = 2*step; sigma = SOURCE force.noise_sd_n (0.15 N); step = 5000/32768 N"},
    "T_B_FORCE_PEAK_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL peak, per plate and total (spatial only)",
        "derivation": "STATISTICAL. |max|y_k| - max|r_k|| <= max_k|noise_k + quant_k| over the same n instants; a union bound over n two-sided Gaussian tails gives failure probability at most 1e-3.",
        "formula": "|peak_c - peak_model| <= z*sigma_eff + step_eff/2 + 0, z = Phi^-1(1 - 1e-3/(2n)); sigma_eff and step_eff as T_B_FORCE_MEAN_STAT"},
    "T_B_FORCE_INTEGRAL_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL trapezoid integral on the native (nominal) grid, per plate and total (spatial only)",
        "derivation": "STATISTICAL. The integral is a linear combination of independent noise terms, so its SD is sigma_eff*sqrt(sum w_k^2). Labelled NOMINAL_GRID_NOT_PHYSICAL_TIME.",
        "formula": "|I_c - I_model| <= 4*sigma_eff*sqrt(sum_k w_k^2) + (step_eff/2)*sum_k w_k + 0, w_k = native trapezoid weights; sigma_eff and step_eff as T_B_FORCE_MEAN_STAT"},
    "T_B_INFORMATIONAL_DISCREPANCY": {
        "applies_to": "INSTRUMENT_MODEL_DISCREPANCY_INFORMATIONAL: model minus latent load (spatial only)",
        "derivation": "reported for context. Never a verdict and never used in any threshold.",
        "formula": "report only: mean and integral differences per plate and total"},
    "T_B_EVENT": {"applies_to": "B EVENT_BRACKET (guide and jitter events, when emitted)",
                  "formula": "reference instant inside the consumer bracket [start, stop]; units must be declared before comparison"},
    "T_B_PROJECTION": {"applies_to": "B CABLE_CONTAINMENT, protected attachment vertical displacement",
                       "derivation": "v_i is the protected attachment height relative to the protected height at the first sample, from linear interpolation of protected frames (normalizer, truth_normalizer.py). No discrepancy allowance.",
                       "formula": "lo_i <= v_i <= hi_i for every SOURCE sample index i (binary); report containment fraction, max violation, width min/median/max"},
}


def build_spec_v2(v1):
    cases = []
    for case in v1["cases"]:
        flags = _case_flags(case)
        expected = sorted(list(p) for p in V.refusal_expectation(**flags))
        pkg = case["package_id"]
        cases.append({
            "case_key": case["case_key"],
            "kind": case["kind"],
            "package_id": pkg,
            "dataset": case["dataset"],
            "consumer_attempt_id": f"{PENDING}:{pkg}",
            "producer_revision": PRODUCER_REVISION_BY_KIND[case["kind"]],
            "acquisition_id": case["acquisition_id"],
            "identity": case["identity"],
            "source_manifest": case["source_manifest"],
            "source_streams": case["source_streams"],
            "capture_evidence": case["capture_evidence"],
            "geometry_witness": case["geometry_witness"],
            "slack_refusal_evidence": case["slack_refusal_evidence"],
            "expected_refusals": expected,
            "refusal_flags": flags,
            "release_window": case["kind"] == "SPATIAL_RELEASE",
            "producer_protocol": PROTOCOL_EVIDENCE[case["case_key"]]["protocol"],
            "protocol_evidence": {**PROTOCOL_EVIDENCE[case["case_key"]],
                                  "pilot_config_sha256": hashlib.sha256(PILOT_CONFIG.read_bytes()).hexdigest()
                                  if case["case_key"] in ("guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0")
                                  else None},
        })
    sup = [{"name": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in sorted(SUPERSESSION_DIR.glob("*.json"))]
    spec = {
        "schema": "RES908-EVALUATION-SPEC-2.0",
        "issue": "RES-908",
        "spec_status": "CANDIDATE_PENDING_LEAD_FREEZE",
        "derived_from": {"spec": "spec-v1.json", "spec_sha256": v1["spec_sha256"],
                         "v1_status": "PRESERVED_UNCHANGED"},
        "claim_ceiling": v1["claim_ceiling"],
        "claim_statement": v1["claim_statement"],
        "not_claimed": v1["not_claimed"],
        "comparison_classes": v1["comparison_classes"],
        "producer": {"repository": "BioSynGenBenchmark",
                     "revision_by_package_kind": PRODUCER_REVISION_BY_KIND,
                     "revision_source": "steward catalog field producer_revision (lead message, 2026-11-30)",
                     "v1_superseded_revision": v1["producer"]["revision"]},
        "consumer": {"repository": "plate2bar-instrument", "pin_status": "UNPINNED_" + PENDING,
                     "pinned_by": "evaluation/res908/pin_cohort.py --publication-log <jsonl>",
                     "consumer_revision": PENDING, "native_build": PENDING, "image_id": PENDING,
                     "projection_id": PENDING, "projection_policy": PENDING,
                     "superseded_cohort": "the 17437d00 attempts of the v1-era cohort are not pinned; the final cohort is a new publication"},
        "admission": {
            "status_on_failure": "REFUSED_ADMISSION",
            "pin_rule": "every cases[].consumer_attempt_id and consumer.{consumer_revision, native_build, image_id, projection_id, projection_policy} must be a publication value (not PENDING_PUBLICATION); otherwise REFUSED_ADMISSION before any bundle is read",
            "rules": [
                "exact pinned attempt id per case (cases[].consumer_attempt_id)",
                "package id equal to cases[].package_id",
                "consumption.json declared_inputs SOURCE/manifest.json original_sha256 equal to cases[].source_manifest.sha256",
                "no attempt listed as superseded_attempt_id in any results/plate2bar/SUPERSESSION index entry",
                "one consumer_revision and one native_extension_sha256 across all 8 cases",
                "isolation.json present in every bundle with exactly the keys image_id, docker_argv_sha256, probe_summary_sha256, probe_passed, native_extension_sha256, projection_id, projection_policy; probe_passed true; native_extension_sha256 equal to the executed native.json identity; one image_id, projection_id and projection_policy across the cohort",
                "absent or incomplete isolation.json FAILS admission (REFUSED_ADMISSION); no case is evaluated",
            ],
            "supersession_index_files": sup,
        },
        "cases": cases,
        "lake": v1["lake"],
        "clock_a": {
            "algorithm": "CLOCK_A_V2_ENDPOINT_NOMINAL",
            "nominal": "beta_n=(y3-y0)/(x3-x0), alpha_n=y0-beta_n*x0 (exact), x = LPT-native capture edges, y = FORCE-native capture edges, fit edges 0 and 3",
            "polygon": ("Feasible polygon of (alpha, beta): fit-edge halfspaces alpha + beta(x_i - e) <= y_i + e and "
                        "alpha + beta(x_i + e) >= y_i - e, beta in [(1-p)/(1+p), (1+p)/(1-p)] with p = 1e-3, "
                        "|alpha| <= 3600(1+beta_max). Vertices by pairwise line intersections in exact rationals. "
                        "Held-out edges admitted only if the joint halfspaces keep a feasible vertex."),
            "B_fit": "max over feasible polygon vertices (alpha,beta) of |(alpha-alpha_n)+(beta-beta_n)x| at both declared LPT window ends (convex, ends suffice)",
            "checks": [
                "consumer nominal_alpha and nominal_beta (num/den) equal the exact endpoint-derived values",
                "consumer polygon vertices (beta, alpha) num/den equal the exact vertex set",
                "beta_interval: num/den equal exact [beta_min, beta_max], or binary64 pair CONTAINS it (lo <= beta_min, hi >= beta_max); never equality",
                "receipt components B_fit (lo and hi ends): exact <= consumer <= exact(1+16u) (+2^-1022 floor), consumer is an upper bound",
                "consumer B_total components dominate the sum of B_fit, B_model, B_sample, B_num within 16u",
                "max_bound_s equals max of the two window-end B_total components",
                "declared LPT window lies inside the SOURCE LPT native time range",
            ],
            "capture_authority": "reference_* keys never read; allowlist extraction (unchanged from v1)",
        },
        "clock_b": {
            "statement": "TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL",
            "rule": "for every LPT native sample in the declared window: |(alpha_c + beta_c x) - y_true(x)| <= B_total, with alpha_c, beta_c the consumer nominal (num/den) and B_total the consumer max_bound_s",
            "protected_inputs": "normalized reference clocks.lpt and clocks.force (offset_s, drift_ppm); rate = 1 + drift_ppm*1e-6",
            "physical_time_claim": "NOT_CLAIMED (relative device map only)",
        },
        "cable": {
            "nominal_estimator": "CABLE_NOMINAL_CLAMPED_POLAR_V1: dz_i = L_i*cos(clamp(theta_i,0,pi)) - L_0*cos(clamp(theta_0,0,pi))",
            "nominal_checks": [
                "every angle.csv sample: clamping only when theta outside [0,pi] and inside [-w, pi+w], w = b_theta + q_theta/2",
                "zero sample exact: consumer dz_0 = 0 and interval [0,0]",
                "T_A_CABLE_NOMINAL per sample against the exact-rational enclosure midpoint",
            ],
            "interval_model": "L in [max(0, ell - q/2), ell + q] (floor quantization plus bounded residual slack excess q/2 on non-slack samples); theta in [max(0, theta_hat - w), min(pi, theta_hat + w)], w = b_theta + q_theta/2; H = L cos theta by corner products over cos enclosures; dz_i = H_i - H_0 interval, dz_0 = [0,0]",
            "interval_check": "consumer lower <= exact lower + tol and consumer upper >= exact upper - tol (soundness), tol = T_A_CABLE_INTERVAL_V2; report width ratio",
            "producer_note": "Observed on the 17437d00 consumer: cable_projection intervals match the approved model to about 1e-9 m on sampled taut, spatial and release rows, and are sound. The producer-side planar reconstruct_vertical (biosyngen/i2/cable_geometry.py::_height_interval) uses [ell, ell+q], narrower below than the approved model; that code is not the consumer output and is recorded as a finding, not as a consumer failure.",
            "slack_samples": "a non-slack sample has spool - length <= q/2 (slack flag is spool > length + q/2)",
        },
        "force_b": {
            "noise_model": "per-sample independent Gaussian noise added AFTER the causal Butterworth filter, per channel, then ADC round-to-nearest (biosyngen/spatial/force_acquisition.py; biosyngen/i2/instruments.py and i1/instruments.py noise after filter)",
            "sigma_n": {"spatial": "SOURCE force.noise_sd_n = 0.15 N per channel (public)",
                        "planar": "SOURCE operator_notes force_front_end noise_sd (paired_export.py:291), output FZ is channel 1; public, not protected"},
            "reference": "noiseless filtered model evaluated at the same true acquisition instants as the observed samples",
            "model_discrepancy_allowance_N": "0. The reference shares the observed sample instants, so no interpolation or timing mismatch enters any statistic. Stated as a derived zero, not a tuned value.",
            "mean": "|mean_consumer - mean_ref| <= 4*sigma_eff/sqrt(n) + step/2 (+ allowance); total: sigma_eff = sqrt(sigma_L^2+sigma_R^2), step_eff = 2*step",
            "peak": "|peak_consumer - max|ref|| <= z*sigma_eff + step/2, z = Phi^-1(1 - 1e-3/(2n)); statistical, per quantity",
            "integral": "|I_consumer - I_ref| <= 4*sigma_eff*sqrt(sum w^2) + step/2*sum w, w = native trapezoid weights; label NOMINAL_GRID_NOT_PHYSICAL_TIME",
            "adc_step_N": "0.152587890625 (= 5000/32768, planar FZ range 5000 and spatial range 5000)",
            "labels": "all B FORCE results are STATISTICAL",
        },
        "refusal_table": {
            "rule": "exact set equality of emitted (code, scope) pairs in refusal.json with cases[].expected_refusals; any missing or unexpected pair is FAIL",
            "common_scopes": list(V.COMMON_SCOPES),
            "slack_correspondence": V.SLACK_CODE_CORRESPONDENCE,
            "slack_check": "slack_bce24d2c must emit the product code, SOURCE angle.csv must contain slack=1 samples, and no vertical payload may be emitted",
            "spatial_processing": "PROCESSING_STATE_UNSUPPORTED on product_automatic_analysis is CORRECT for the manufactured filtered FORCE label only; observation-domain FORCE results must still be present",
        },
        "windows": {
            "A_FULL_RECORD": "all SOURCE sample indices; observation-domain verification, no protected time",
            "B_PRE_RELEASE": "samples whose TRUE physical time (normalized force_true_sample_times_s) is below the normalized release_time_s; contiguous prefix; selected only in the protected phase",
            "phase_separation": "A and B rows are reported separately; B window statistics are NOT_EMITTED unless the consumer emits window statistics",
        },
        "protected_custody": {
            "index": "protected/references/<package_id>.json = {kind: ProtectedReferenceIndex, package_id, catalog_sha256}",
            "catalog": "protected/objects/sha256/<hh>/<catalog_sha256> = ProtectedReferenceCatalog {kind, package_id, files[{role, original_relative_path, sha256, bytes, media_type}]}",
            "files": "each files[] entry at protected/objects/sha256/<hh>/<sha256>, verified by sha256 and byte length",
            "roles_by_kind": {
                "PLANAR_CONSTRAINED_GUIDE": ["truth-checksums", "truth-reference", "truth-support-intervals"],
                "PLANAR_CONSTRAINED_GUIDE_JITTER": ["truth-checksums", "truth-reference", "truth-support-intervals"],
                "PLANAR_CABLE_TAUT": ["truth-checksums", "truth-context-qualification", "truth-mechanics-submission", "truth-model-events", "truth-reference", "truth-support-intervals"],
                "PLANAR_CABLE_SLACK": ["truth-checksums", "truth-context-qualification", "truth-mechanics-submission", "truth-model-events", "truth-reference", "truth-support-intervals"],
                "SPATIAL_HOLD": ["truth-reference", "truth-checksums"],
                "SPATIAL_RELEASE": ["truth-reference", "truth-checksums"]},
            "selection": "by role name only; every role listed for the kind must be present, else refused",
            "producer_revision": "catalog field: 9732c84 for the four RES-524 packages (design authority), 2553b36 replay for RES-840 (steward registration)",
            "loading_rule": "the evaluator loads protected references ONLY through this index -> catalog -> object chain with hash verification; any mismatch refuses the case",
            "normalizer": {"id": TN.NORMALIZER_ID, "version": TN.NORMALIZER_VERSION,
                           "writer_code_refs": TN.WRITER_CODE_REFS,
                           "comparability_by_kind": TN.COMPARABILITY,
                           "rule": "Phase B compares only comparisons labelled COMPARABLE; every other label is reported, never computed"},
            "receipt_binding": "EvaluationReceipt.protected_reference = catalog_sha256",
        },
        "force_model_reference": {
            "name": MR.NAME,
            "applies_to": ["SPATIAL_HOLD", "SPATIAL_RELEASE"],
            "producer_code_refs": MR.CODE_REFS,
            "construction": "latent per-plate loads from routing (export_spatial_hold_observations.py:46,49-52) -> analog_bin_average -> causal Butterworth with lfilter_zi initial state -> np.interp at the protected TRUE force instants; noise_sd_n = 0; ADC not applied",
            "discrepancy_allowance_N": 0,
            "discrepancy_allowance_rule": "same model on both sides: the consumer is compared with the producer model it implements, so no model-discrepancy term is added",
            "thresholds": "v2 statistical thresholds with sigma = SOURCE force.noise_sd_n (0.15 N), quantization step/2 per channel, total 2*step and sqrt(2)*sigma",
            "same_sample_identity": "SOURCE force.csv sample_index; instants = force_true_times_s[sample_index]",
            "informational": {"label": "INSTRUMENT_MODEL_DISCREPANCY_INFORMATIONAL", "verdict": "NONE_NOT_A_CHECK",
                              "content": "model minus latent mean and integral per plate and total, reported only"},
            "planar": "MODEL_DOMAIN_MISMATCH_NOT_COMPARED: the planar truth carries per-contact support forces (support_intervals.csv), but the planar instrument chain (DualPlate gains and offset, cross-talk, 250 Hz filter, per-plate routing, noise, ADC) is not reproducible from the truth alone without re-running the world; not encoded in this amendment",
        },
        "phase_gate": {
            "A": "run_observation_domain_v2: no protected reference read",
            "B": "requires RES908_PROTECTED_PHASE=1, expected spec sha256 equal to the in-file spec_sha256, committed spec-v2.sha256 equal, and RES908_V2_FROZEN_BY_LEAD equal to the spec sha256",
        },
        "publication": {
            "receipt": "EvaluationReceipt exchange-v1 fields: execution_id, specification (file-byte sha256 of spec-v2.json), result_bundle (canonical sha of the finalized bundle manifest), protected_reference (catalog sha), outcomes (file-byte sha), disposition",
            "command": "python -m scripts.biomechanics_lake --root LAKE publish-evaluation ATTEMPT RECEIPT SPEC OUTCOMES",
            "readback": "read the PublicationReceipt, the EvaluationReceipt object, and specification and outcomes objects from protected/objects and compare bytes",
        },
        "new_consumer_outputs": {
            "status": "NOT_VERIFIED_IN_EXISTING_BUNDLES",
            "expected": [
                "bilateral TOTAL FORCE mean, peak, integral (A exact recomputation on the same samples; tolerances as v1)",
                "paired-path FORCE observation results for guide and jitter (jitter integral labelled NOMINAL_GRID_NOT_PHYSICAL_TIME)",
                "bounded clock receipts for taut and slack",
                "guide attachment displacement d_i - d_0 (A exact)",
                "observation identity records (A recomputed: sample_index first, last, count, gaps, canonical binary64 hashes of time and channel columns)",
            ],
            "extraction": "adapter methods raise NotEmitted until a bundle carries the key; no value is computed from consumer data",
        },
        "blindness_disclosure": "The guide (827b4359) clock B comparison is not blind with respect to producer clock parameters. The public SOURCE manifests of the planar packages contain producer drift and offset parameters (synchronization.stream_mappings.{force,lpt}.offset_s and drift_scale), and the planar operator_notes contain the front-end noise_sd and filter cutoff. The consumer does not see these after projection 1.2, per the lead's statement, but they remain in the public SOURCE packages. Not a blind benchmark.",
        "known_development_controls": "The eight packages are known development controls of manufactured producer models. They are not a blind benchmark, population validation, biological validation, real paired force/LPT validation, or physical/measurement (C2+) evidence.",
        "tolerances": TOLERANCES_V2,
        "status_vocabulary": v1["status_vocabulary"] + ["REFUSED_ADMISSION", "REFUSED_PROTECTED_CUSTODY", "STATISTICAL"],
        "report_metrics": v1["report_metrics"] + ["containment_fraction", "width_ratio", "statistical_margin"],
        "phase_separation_note": "Phase A (observation domain, no protected time) and Phase B (protected physical-time window) are reported separately.",
    }
    spec["spec_sha256"] = E.spec_digest(spec)
    return spec


def write_spec_v2(spec):
    data = E.canonical_bytes(spec)
    V2_PATH.write_bytes(data)
    file_sha = hashlib.sha256(data).hexdigest()
    V2_HASH_PATH.write_text(f"{spec['spec_sha256']}  spec-v2.json\n", encoding="ascii", newline="\n")
    return file_sha


if __name__ == "__main__":
    v1 = json.loads(V1_PATH.read_bytes().decode("utf-8"))
    spec = build_spec_v2(v1)
    print("spec_sha256", spec["spec_sha256"])
    print("file_sha256", write_spec_v2(spec))
