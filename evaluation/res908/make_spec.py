"""Generate evaluation/res908/spec-v1.json and spec-v1.sha256 (RES-908 preparation).

Reads only public lake records: dataset membership, package records (digests of
SOURCE and DIAGNOSTICS artifacts), and the identifying keys (case_id, trial_id,
profile_id) of each SOURCE manifest whose bytes are pinned by its package record.
It never opens TRUTH, protected reference values, derived/vertical.csv, or any
consumer result. The output is canonical JSON: sorted keys, compact separators,
ASCII, one terminal LF. spec_sha256 is the SHA-256 of the canonical bytes of the
object with the spec_sha256 field removed.

Usage: python make_spec.py --lake E:/Data/Lake/Biomechanics --out-dir evaluation/res908
"""

import argparse
import hashlib
import json
from pathlib import Path

PRODUCER_REVISION = "8c18d818d580cae81ce7104c52a0e4110fe64401"
U = "2^-53"

DATASETS = [
    ("res524-planar-development", "3", "11b5d34e6159899fbe48d8121f397d82f675bb24989b32bd1cf2e21a458fa23d"),
    ("res524-slack-negative", "2", "b41ae27b3d87defd4424ab5c1075361c9ead105807ac19c5b13ed923d1815d62"),
    ("res840-spatial-hold", "1", "eec762ef650dd58f1274a192dfe401403b285a6862958c0c22d99da40c955212"),
]

# Package ids and the expected dataset membership (checked against the lake records).
CASES = [
    # key, package id, dataset, kind
    ("guide_827b4359", "827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98",
     "res524-planar-development", "PLANAR_CONSTRAINED_GUIDE"),
    ("jitter_9f0b6d0a", "9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b",
     "res524-planar-development", "PLANAR_CONSTRAINED_GUIDE_JITTER"),
    ("slack_bce24d2c", "bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6",
     "res524-slack-negative", "PLANAR_CABLE_SLACK"),
    ("taut_bd2bd8c0", "bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4",
     "res524-planar-development", "PLANAR_CABLE_TAUT"),
    ("spatial_ea5349b7", "ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e",
     "res840-spatial-hold", "SPATIAL_HOLD"),
    ("spatial_bff17ec3", "bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6",
     "res840-spatial-hold", "SPATIAL_HOLD"),
    ("spatial_19759f46", "19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45",
     "res840-spatial-hold", "SPATIAL_HOLD"),
    ("release_02b17a33", "02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508",
     "res840-spatial-hold", "SPATIAL_RELEASE"),
]

SUPERSEDED = [
    ("bd2bd8c0", "plate2bar-cc7a01f7e847-60a16491-7c0891674656", "07d1ba18a9a143a0fd8c1f872a0424829e04bc769d9c628531cd2dccc4c7f6e9"),
    ("ea5349b7", "plate2bar-f29834b675b9-60a16491-58ff8c28c15c", "de5c3179cf3a2f180c6ff0c0429dfa46d61ac05e3a16c9daec214b784c899de2"),
    ("bff17ec3", "plate2bar-8a36018a8fdd-60a16491-1c4179ad001e", "6f50e1970b11590a7b5a1cd441cbaba57b6aad569ff629bda46255e682525f12"),
    ("19759f46", "plate2bar-ce06ed24b53a-60a16491-93e8ff7de8e7", "25124c4d0d4c2d4573135b5b3380db37edc1cba6d75c0983f2881b596237235f"),
    ("02b17a33", "plate2bar-76ce2f07373c-60a16491-018aaa40d5b2", "39df09dba4fae44e165cc691e0daa20cd30fcc03841c0e3fa6a4d89a7542e8e5"),
]

REFUSAL_JITTER = "UNBOUNDED_SAMPLE_JITTER_DECLARED"
REFUSAL_SLACK = "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def spec_hash(obj):
    body = {k: v for k, v in obj.items() if k != "spec_sha256"}
    return hashlib.sha256(canonical(body)).hexdigest()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_package(lake, pid):
    raw = (lake / "source/packages" / f"{pid}.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != pid:
        raise SystemExit(f"package record digest mismatch: {pid}")
    return json.loads(raw.decode("utf-8"))


def source_identity(lake, record):
    manifest = next(a for a in record["artifacts"] if a["path"] == "SOURCE/manifest.json")
    obj = lake / "source/objects/sha256" / manifest["sha256"][:2] / manifest["sha256"]
    if sha256_file(obj) != manifest["sha256"]:
        raise SystemExit("SOURCE manifest bytes do not match package record")
    data = json.loads(obj.read_text(encoding="utf-8"))
    return {k: data[k] for k in ("case_id", "trial_id", "profile_id", "acquisition_id") if k in data}


def artifact_entry(record, path):
    for a in record["artifacts"]:
        if a["path"] == path:
            return {"path": a["path"], "sha256": a["sha256"], "bytes": a["bytes"], "role": a["role"]}
    return None


def build(lake):
    datasets = []
    for name, version, digest in DATASETS:
        rec_path = lake / "catalog/datasets" / name / f"{version}.json"
        if sha256_file(rec_path) != digest:
            raise SystemExit(f"dataset record digest mismatch: {name}/{version}")
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        datasets.append({"dataset_id": name, "version": version, "record_sha256": digest,
                         "packages": rec["packages"]})

    cases = []
    for key, pid, dataset, kind in CASES:
        record = load_package(lake, pid)
        ds = next(d for d in datasets if d["dataset_id"] == dataset)
        if pid not in ds["packages"]:
            raise SystemExit(f"package {pid} not in dataset {dataset}")
        ident = source_identity(lake, record)
        streams = {}
        for stream in ("force", "lpt", "angle"):
            entry = artifact_entry(record, f"SOURCE/streams/{stream}.csv")
            if entry:
                streams[stream] = entry
        cases.append({
            "case_key": key,
            "package_id": pid,
            "dataset": {"dataset_id": dataset, "version": ds["version"]},
            "kind": kind,
            "acquisition_id": record["acquisition_id"],
            "identity": ident,
            "source_manifest": artifact_entry(record, "SOURCE/manifest.json"),
            "source_streams": streams,
            "capture_evidence": artifact_entry(record, "DIAGNOSTICS/capture_authority.json"),
            "geometry_witness": artifact_entry(record, "DIAGNOSTICS/geometry_witness.json"),
            "slack_refusal_evidence": artifact_entry(record, "DIAGNOSTICS/slack_refusal.json"),
            "consumer_attempt": "RESOLVE_FROM_FINAL_ATTEMPT_RECORD_SINGLE_HEAD",
        })
    return datasets, cases


PROJECTION_REFUSAL_RULE = (
    "Supported projection expected. A refusal is CORRECT_REFUSAL only if its code is in "
    "PROJECTION_GEOMETRY_REFUSAL_CODES AND the evaluator finds slack=1 samples in the SOURCE angle.csv "
    "slack column; otherwise FAIL.")
PROJECTION_GEOMETRY_REFUSAL_CODES = [REFUSAL_SLACK, "LPT_CABLE_GEOMETRY_UNSUPPORTED"]


def expectations(case):
    k = case["kind"]
    exp = {}
    # CLOCK_IDENT_A: device-native inter-device map only. CLOCK_CONTAINMENT_B: protected true map.
    if k == "PLANAR_CONSTRAINED_GUIDE":
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["GUIDE_ATTACHMENT_DISPLACEMENT_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["EVENT_BRACKET_B"] = dict(cls="B", expected="NOT_EMITTED_OR_CONTAINED_IN_BRACKET",
                                      reference_keys=["events.mathematical_motion_start_s", "events.bottom_s",
                                                      "events.motion_end_s"])
        exp["ANALYTICAL_MECHANICS"] = dict(cls="B", expected="TYPED_REFUSAL_OR_ADMITTED_EVIDENCE")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "PLANAR_CONSTRAINED_GUIDE_JITTER":
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="RECOMPUTE_ONLY_NO_COUPLED_MAP_EMITTED")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="NOT_APPLICABLE_REFUSED")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected=f"REFUSED_WITH:{REFUSAL_JITTER}")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE_SAMPLE_DOMAIN")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["EVENT_BRACKET_B"] = dict(cls="B", expected="NOT_EMITTED")
    elif k == "PLANAR_CABLE_SLACK":
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_PROJECTION_WHOLE_RECORD"] = dict(
            cls="A", expected=f"WHOLE_RECORD_REFUSAL:{REFUSAL_SLACK}", slack_required=True,
            rule="Whole-record refusal required. No partial vertical may be emitted. Refusal code must equal "
                 f"{REFUSAL_SLACK} and SOURCE angle.csv must contain slack=1 samples.")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected=f"REFUSED_WITH:{REFUSAL_SLACK}")
    elif k == "PLANAR_CABLE_TAUT":
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE",
                                         refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL",
                                             refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES",
                                          refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["COM_3D_POWER"] = dict(cls="B", expected="TYPED_REFUSAL")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "SPATIAL_HOLD":
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["FORCE_STATS_B_MODEL"] = dict(cls="B", expected="WITHIN_STATISTICAL_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE",
                                         refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL",
                                             refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES",
                                          refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "SPATIAL_RELEASE":
        window = "PRE_RELEASE_WINDOW_PROTECTED"
        exp["CLOCK_IDENT_A"] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL", window=window)
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE", window=window)
        exp["FORCE_STATS_B_MODEL"] = dict(cls="B", expected="WITHIN_STATISTICAL_TOLERANCE", window=window)
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="SUPPORTED_PROJECTION_WITHIN_A_TOLERANCE",
                                         window=window, refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL",
                                             window=window, refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES", window=window,
                                          refusal_rule=PROJECTION_REFUSAL_RULE)
        exp["POST_RELEASE_MECHANICS"] = dict(cls="B", expected="TYPED_REFUSAL")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED_FOR_PRE_RELEASE")
    else:
        raise SystemExit(f"unknown kind {k}")
    return exp


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake", type=Path, default=Path("E:/Data/Lake/Biomechanics"))
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    datasets, cases = build(args.lake)
    for c in cases:
        c["expected_outcomes"] = expectations(c)
    spec = {
        "schema": "RES908-EVALUATION-SPEC-1.0",
        "issue": "RES-908",
        "spec_status": "CANDIDATE_PENDING_LEAD_FREEZE",
        "claim_ceiling": "C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY",
        "claim_statement": (
            "Independent manufactured conformance of eight frozen consumer packages against "
            "producer-declared models. Known development controls: not a blind benchmark, "
            "not population validation, not biological validation, not real paired force/LPT "
            "validation, not physical or measurement (C2+) evidence."),
        "not_claimed": ["BLIND_BENCHMARK", "POPULATION_VALIDATION", "BIOLOGICAL_VALIDATION",
                        "REAL_PAIRED_FORCE_LPT_VALIDATION", "C2_MEASUREMENT", "PHYSICAL_VALIDATION"],
        "producer": {"repository": "BioSynGenBenchmark", "revision": PRODUCER_REVISION,
                     "evaluator_branch": "claude/res908-evaluator"},
        "consumer": {"repository": "plate2bar-instrument", "result_access": "NOT_OPENED_IN_PREP",
                     "binding_rule": ("Evaluate only the final attempt records whose consumer revision, native build "
                                      "identity and attempt id are recorded in each record. All 8 packages must share one "
                                      "integrated consumer head and one native build identity. Mixed revisions are REFUSED "
                                      "(no evaluation). Attempts from earlier revisions are not evaluated."),
                     "superseded_attempts_excluded": [
                         {"package_prefix": p, "attempt_id": a, "manifest_digest": d} for p, a, d in SUPERSEDED]},
        "lake": {"root_label": "lake-root", "dataset_record_rule": "sha256 of the dataset record file bytes",
                 "package_id_rule": "sha256 of the package record file bytes (verified by make_spec.py)",
                 "datasets": datasets},
        "comparison_classes": {
            "A": {"name": "OBSERVATION_DOMAIN_NUMERICAL",
                  "definition": "consumer output vs an independent reference computed by evaluate.py from the same authorized SOURCE observations; binary64 numerical tolerance only"},
            "B": {"name": "MANUFACTURED_REFERENCE_CONFORMANCE",
                  "definition": "consumer output vs protected TRUTH/model reference under stated model assumptions; containment or statistical tolerance only; never merged with A"},
            "C": {"name": "EMPIRICAL_VALIDATION", "status": "NOT_PERFORMED",
                  "reason": "no real-device or reference study in scope"},
        },
        "phase_gate": {
            "A": "evaluate.run_observation_domain: no TRUTH access",
            "B": ("evaluate.run_protected_conformance refuses unless environment RES908_PROTECTED_PHASE=1 "
                  "and the spec file hash matches spec-v1.sha256 and the in-file spec_sha256"),
        },
        "constants": {
            "u_binary64": U,
            "clock": {"fit_edges": [0, 3], "held_out_edges": [1, 2], "beta_relative_bound_p": "1e-3",
                      "alpha_bound_s": "3600*(1+beta_max)", "slack_s": "16*u*max(1,max|x|,max|y|)"},
            "force_model": {"sample_rate_hz": 1000, "noise_sd_n": "0.15", "adc_step_n": "0.152587890625",
                            "adc_limits_n": [-5000, 4999.847412109375],
                            "effective_count_factor_f": "2*fc/fs = 2*100/1000 = 0.2",
                            "filter_model_B_spatial": {
                                "analog_rate_hz": 10000, "bins_per_solver_step": 10,
                                "filter": "butter order 2, low-pass 100 Hz, scipy sos, zi scaled by first sample",
                                "bin_centres_s": "(k+0.5)/10000",
                                "reference_value_at": "linear interpolation at protected true sample time"}},
            "cable": {"encoder_quantum_m": "from SOURCE manifest (encoder_resolution_m, lpt)",
                      "angle_uncertainty_rad": "error_bound_rad + resolution_rad/2 from SOURCE manifest",
                      "length_interval": "[reading, reading + one encoder count] (floor encoder)"},
        },
        "tolerances": {
            "T_A_MEAN": {"applies_to": "A FORCE_STATS mean, per channel left/right/total",
                         "formula": "|mean_c - mean_r| <= 2*n*u*max_i|x_i|",
                         "derivation": "naive binary64 summation of n terms gives |sum error| <= n(n-1)u sum|x| <= n^2 u max|x|, divided by n gives (n-1)u max|x|; the division adds u|mean| <= u max|x|; total <= n u max|x|; factor 2 is margin."},
            "T_A_PEAK": {"applies_to": "A FORCE_STATS peak = max_i |x_i|",
                         "formula": "|peak_c - peak_r| <= 2*u*max_i|x_i|",
                         "derivation": "each consumer sample differs from exact by at most u|x_i| (one rounding for total = left+right, zero for raw channels); max is 1-Lipschitz in sup norm."},
            "T_A_INTEGRAL": {"applies_to": "A FORCE_STATS trapezoid integral on native timebase, N s",
                             "formula": "|I_c - I_r| <= (n+2)*u*sum_k|tau_k| + 2*n*u*T_max*max|x|, tau_k = dt_k*(x_k+x_{k+1})/2",
                             "derivation": "summation rounding of n+2 operations; time differences dt_k = t_{k+1}-t_k carry at most 2u*T_max representation error each, contributing at most 2u*T_max*max|x| per term. T_max = max |native time| on the window."},
            "T_A_CABLE_NOMINAL": {"applies_to": "A CABLE_DZ_NOMINAL, dz_i = L_i cos(theta_i) - L_0 cos(theta_0)",
                                  "formula": "|dz_c - dz_r| <= 4e-15*(L_i + L_0) + 4*u*|dz_r|",
                                  "derivation": "cos evaluated in binary64 has error <= 2u; product with L and subtraction add about 3u per term; total <= 6u(L_i+L_0) + 2u|dz| < 4e-15(L_i+L_0) + 4u|dz|. The reference cos is an exact-rational Taylor value with remainder < 2^-80, negligible."},
            "T_A_CABLE_INTERVAL": {"applies_to": "A CABLE_INTERVAL_SOUND endpoints",
                                   "formula": "lo_c <= lo_r + tol and hi_c >= hi_r - tol, tol = 4e-15*(L_i+L_0) + 4*u*max(|lo_r|,|hi_r|)",
                                   "derivation": "same rounding model as T_A_CABLE_NOMINAL applied to each endpoint; containment is one-sided (soundness). Narrower-than-exact consumer intervals fail; wider intervals pass and are reported as width."},
            "T_A_CLOCK": {"applies_to": "A CLOCK_IDENT: LPT-native -> FORCE-native relative map from device edges",
                          "formula": ("polygon vertices and beta interval: exact equality of rationals (num/den strings) with the "
                                      "independent recomputation; B_total_s >= max over the LPT edge range of the independent envelope "
                                      "- slack, slack = 16*u*max(1, max|x_i|, max|y_i|) seconds, applied to the binary64 B_total only"),
                          "derivation": ("Polygon and beta interval are rational functions of the input binary64 edges and "
                                         "are compared exactly. B_total is a binary64 field from consumer arithmetic on times <= T_max "
                                         "seconds, so 16u*max(...) absorbs its rounding; capture error 2e-6 s is many orders larger. "
                                         "The relative map is not physical SI time; no physical-time claim is made.")},
            "T_A_SAMPLE": {"applies_to": "A raw sample identity FORCE and LPT",
                           "formula": "exact equality of binary64 values parsed from the SOURCE CSV text",
                           "derivation": "pass-through of stored values, no arithmetic."},
            "T_A_GUIDE_ATTACHMENT": {"applies_to": "A GUIDE_ATTACHMENT_DISPLACEMENT, d_i - d_0 with sign +1 (frame UP)",
                                     "formula": "|d_c - (d_src_i - d_src_0)| <= 4*u*(|d_src_i| + |d_src_0|)",
                                     "derivation": "one subtraction with rounding u|result| plus sign and storage; factor 4 is margin."},
            "T_B_CLOCK": {"applies_to": "B CLOCK_CONTAINMENT: consumer relative map vs TRUE RELATIVE map (protected)",
                          "formula": ("for LPT-native x in the consumer qualified LPT window (both window ends and every LPT sample "
                                      "native time inside it): y_true(x) = oF + rF*(x - oL)/rL with rate r = 1 + drift_ppm*1e-6; "
                                      "require |(alpha_c + beta_c*x) - y_true(x)| <= B_total_c (binary, no inflation). Exact Fraction arithmetic. "
                                      "Report margin = B_total - max error and the max-error location."),
                          "derivation": ("The protected device clock parameters define the true relative LPT->FORCE map. "
                                         "The consumer relative map does not establish physical SI time, so the verdict uses the "
                                         "relative map only. Physical-time comparison is reported as INFORMATIONAL_NOT_CLAIMED and is "
                                         "outside the verdict. Jitter is zero in all registered clocks that reach this check; the jitter case is refused before it.")},
            "T_B_PROJECTION": {"applies_to": "B CABLE_CONTAINMENT, protected attachment vertical displacement",
                               "formula": "lo_i <= v_i <= hi_i for all i (binary, no inflation); report containment fraction, max violation max_i max(lo_i-v_i, v_i-hi_i, 0), and width min/median/max",
                               "derivation": "v_i is the protected attachment height relative to the protected height at the first sample, using linear interpolation between protected solver frames. Interpolation error between frames is a stated model assumption, not absorbed into the interval."},
            "T_B_FORCE_MEAN": {"applies_to": "B FORCE_STATS_B_MODEL mean",
                               "formula": "|mean_obs - mean_model| <= 4*sigma/sqrt(f*n) + step/2, sigma = 0.15 N, step = 0.152587890625 N, f = 2*fc/fs = 0.2",
                               "derivation": "STATISTICAL 4-sigma acceptance threshold, not a deterministic bound. LEAD DECISION: f = 2*fc/fs = 0.2 (n_eff = 0.2 n) is kept as the conservative choice. Reason: the declared producer noise is independent per sample (f would be 1), so 0.2 inflates sigma by sqrt(5) and avoids false FAILs from modelling slack. Quantization error per sample <= step/2 is deterministic."},
            "T_B_FORCE_PEAK": {"applies_to": "B FORCE_STATS_B_MODEL peak",
                               "formula": "|peak_obs - peak_model| <= sigma_eff*z_n + step/2, z_n = Phi^-1(1 - 0.0005/n)",
                               "derivation": "STATISTICAL: |max(m+e) - max(m)| <= max_i|e_i| + quant; a Gaussian tail bound at total per-window failure probability 1e-3."},
            "T_B_FORCE_INTEGRAL": {"applies_to": "B FORCE_STATS_B_MODEL trapezoid integral (native dt)",
                                   "formula": "|I_obs - I_model| <= 4*sigma_eff*sqrt(sum_k w_k^2) + (step/2)*sum_k w_k, w_k = trapezoid weights on the native grid",
                                   "derivation": "STATISTICAL 4-sigma on the noise part (independent samples) plus deterministic quantization bound. Model values are evaluated at protected true sample times so clock drift does not enter."},
            "T_B_EVENT": {"applies_to": "B EVENT_BRACKET",
                          "formula": "reference instant in consumer bracket [start, stop] (binary)",
                          "derivation": "bracket containment; no tolerance."},
            "EXACT": {"applies_to": "refusal codes, dispositions, identities",
                      "formula": "string equality"},
        },
        "cases": cases,
        "windows": {
            "W_FULL": "all SOURCE sample indices in the stream (no truncation)",
            "W_PRE_RELEASE": ("release quantities (release_02b17a33) use the pre-release window. Its physical-time boundary "
                              "needs the protected clock map, so A-phase release window quantities are BLOCKED_PROTECTED_WINDOW and "
                              "the window is evaluated in the B phase with the protected physical times, boundary 1.0 s "
                              "(scheduled release from the public acquisition id finger_release_at_1s)."),
        },
        "clock_a": {
            "inputs": {
                "device_native_edges": "DIAGNOSTICS/capture_authority.json devices.lpt.edge_native_times_s (x) and devices.force.edge_native_times_s (y) ONLY",
                "bound": "capture_error_bound_s, contract_id, mechanism, capture_accuracy_status, fit_edge_indices, held_out_edge_indices",
                "reference_edge_times_s": "PROTECTED. Never read in phase A. Used only by the B-phase protected clock check.",
                "loader": ("evaluate.extract_capture_device_view: key-allowlist loader. Parses the file, returns only the allowlisted "
                           "keys, and discards everything else. A test asserts that no reference_* key is returned.")},
            "identification": ("Relative map LPT-native -> FORCE-native, y = alpha + beta*x with x = LPT-native edges and "
                               "y = FORCE-native edges. Both devices observed the same four external pulse edges, so this map is "
                               "identifiable from device edges alone. It is a RELATIVE device map and does not establish physical SI time. "
                               "Fit edges 0 and 3, held-out edges 1 and 2, each edge within capture_error_bound_s on both sides."),
            "algorithm": ("Feasible polygon of (alpha, beta): fit-edge halfspaces "
                          "alpha + beta(x_i - e) <= y_i + e and alpha + beta(x_i + e) >= y_i - e, "
                          "beta in [(1-p)/(1+p), (1+p)/(1-p)] with p = 1e-3, |alpha| <= 3600(1+beta_max). "
                          "Vertices by pairwise line intersections in exact rationals. Held-out edges admitted only if the "
                          "joint halfspaces keep a feasible vertex. Envelope about the vertex centroid."),
            "consumer_checks": ["consumer polygon vertices (num/den strings) equal the independent vertex set exactly",
                                "consumer beta interval (num/den strings) equals the independent [min beta, max beta] exactly",
                                "consumer B_total_s (binary64) >= independent envelope over the LPT edge range - 16u slack",
                                "consumer refuses if the independent identification refuses (held-out or fit infeasible)",
                                "jitter case: a consumer coupled map is a FAIL"]},
        "bounded_mechanics_rule": ("Analytical apparatus mechanics (guide, planar) are scored only if the consumer result "
                                   "admits mass, support and initial conditions with evidence. SOURCE manifests declare none "
                                   "(checked: no mass, inertia, support or initial-condition keys). Otherwise a typed refusal "
                                   "passes and any emitted mechanics claim fails."),
        "events_rule": ("Candidate events are compared only if the consumer emits brackets. Absent brackets record NOT_EMITTED "
                        "(neither PASS nor FAIL). Reference instants (guide only, writer biosyngen/i2/paired_export.py:115): "
                        "events.mathematical_motion_start_s, events.bottom_s, events.motion_end_s."),
        "projection_refusal_rule": PROJECTION_REFUSAL_RULE,
        "projection_geometry_refusal_codes": PROJECTION_GEOMETRY_REFUSAL_CODES,
        "protected_inputs": {
            "clock_parameters": {
                "planar": ("TRUTH reference.json clocks.force and clocks.lpt: writer biosyngen/i2/paired_export.py:254 and :324, "
                           "fields offset_s, drift_ppm (sample_period_s, jitter_sd_s also written). Rate = 1 + drift_ppm*1e-6 "
                           "(DeviceClock.rate_scale, biosyngen/i1/instruments.py:59-61)."),
                "spatial": ("TRUTH reference.json.gz force_clock and lpt_clock: writer scripts/export_spatial_hold_observations.py:118 "
                            "(asdict of the device clock; same fields and rate definition)."),
                "map": "y_true(x) = oF + rF*(x - oL)/rL, x LPT-native, y FORCE-native (relative, not physical)"},
            "note": ("Key names derived from producer writer code, not from any truth file. Fields marked "
                     "resolve_at_protected_phase_from_code have no writer confirmation and must be read from code at the protected phase."),
            "planar_reference": {
                "path": "TRUTH/<case>/reference.json (writer biosyngen/i2/paired_export.py:318-325)",
                "keys": {
                    "physics_times_s": "writer paired_export.py:322",
                    "attachment_vertical_m": "writer paired_export.py:116 (guide) and :162 (cable); bar_vertical_m has no writer and is not used",
                    "lpt_true_sample_times_s": "writer paired_export.py:322",
                    "force_true_sample_times_s": "writer paired_export.py:323",
                    "clocks.force / clocks.lpt": "writer paired_export.py:254 and :324 (fields sample_period_s, offset_s, drift_ppm, jitter_sd_s)",
                    "events.mathematical_motion_start_s / events.bottom_s / events.motion_end_s": "writer paired_export.py:115 (guide only)",
                    "world_kind": "writer paired_export.py:113 and :161",
                    "termination, source_manifest_sha256": "writer paired_export.py:325",
                    "frames[].t and frames[].bar_frame": "resolve_at_protected_phase_from_code (not confirmed by a planar writer)"}},
            "spatial_reference": {
                "path": "TRUTH/<case>/reference.json.gz + checksums.sha256 (writer scripts/export_spatial_hold_observations.py:116-127)",
                "keys": {
                    "force_true_times_s": "writer export_spatial_hold_observations.py:117",
                    "lpt_true_times_s": "writer export_spatial_hold_observations.py:117",
                    "controls.release_at_s": "writer export_spatial_hold_observations.py:120 and :63",
                    "source_manifest_sha256": "writer export_spatial_hold_observations.py:116",
                    "frames[].t": "resolve_at_protected_phase_from_code (verifier reads it; writer frame construction not traced)",
                    "frames[].contacts and frames[].bar_frame": "writers biosyngen/spatial/receiving_grasp_v2.py:397,415 (bar_frame); contacts from the solver frame"}},
            "evaluator_zone": "protected reference digests and protected catalogs belong to the evaluator zone (lake README)"},
        "report_metrics": ["max_abs_error", "signed_bias", "rmse_trajectory", "interval_containment_fraction",
                           "interval_width_min_median_max", "clock_window_coverage", "expected_vs_observed_refusal_code_equality",
                           "not_emitted_counts", "status_counts_per_class"],
        "status_vocabulary": ["PASS", "FAIL", "NOT_EMITTED", "REFUSED_AS_EXPECTED", "REFUSED_UNEXPECTED",
                              "NOT_APPLICABLE", "NOT_IMPLEMENTED", "NOT_PERFORMED", "BLOCKED_OPEN_DECISION",
                              "BLOCKED_PROTECTED_WINDOW", "REFUSED_MIXED_CONSUMER_REVISION", "CORRECT_REFUSAL",
                              "INFORMATIONAL_NOT_CLAIMED"],
    }
    spec["spec_sha256"] = spec_hash(spec)
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "spec-v1.json").write_bytes(canonical(spec))
    (out / "spec-v1.sha256").write_text(f"{spec['spec_sha256']}  spec-v1.json\n", encoding="ascii", newline="\n")
    print(spec["spec_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
