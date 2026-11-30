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
    # key, package id, dataset, kind, consumer attempt (current, not superseded), consumer commit
    ("guide_827b4359", "827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98",
     "res524-planar-development", "PLANAR_CONSTRAINED_GUIDE", "plate2bar-6b53c71ad8f9-60a16491-dbc7623342ad",
     "f33bd20d521bd675c8bad3881a8e66cce494bfb4a36d09ff614745e6c3587753", "60a16491"),
    ("jitter_9f0b6d0a", "9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b",
     "res524-planar-development", "PLANAR_CONSTRAINED_GUIDE_JITTER", "plate2bar-89dccf6390da-60a16491-fef1e86a6d6b",
     "92eee229af48dccdb7dff328fff63ae54bd8155d001e010a5f153e6639ff9d86", "60a16491"),
    ("slack_bce24d2c", "bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6",
     "res524-slack-negative", "PLANAR_CABLE_SLACK", "plate2bar-e2ab49caa887-60a16491-886492b11a6e",
     "4831acd85096dcabe2950ca2557b0d4498147724b60ba74ba92752c0cfe31347", "60a16491"),
    ("taut_bd2bd8c0", "bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4",
     "res524-planar-development", "PLANAR_CABLE_TAUT", "plate2bar-cc7a01f7e847-c38474c8-c08d13597751",
     "dd75831f524d816da0240c2f2a0cad355d91f664e5ca831dedc5908a6edb75b3", "c38474c8"),
    ("spatial_ea5349b7", "ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e",
     "res840-spatial-hold", "SPATIAL_HOLD", "plate2bar-50f80be5bc55-c38474c8-23cbecffe4e1",
     "897f82e043b4e18c47fbe13d115c629efe631e114d65b44c58ff2f940f6b0b1c", "c38474c8"),
    ("spatial_bff17ec3", "bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6",
     "res840-spatial-hold", "SPATIAL_HOLD", "plate2bar-3de9b0095750-c38474c8-114c9f420218",
     "261744cb8d92dccdfdccfaba036a86b42dac3b9a57c4901faa7ca73d27927982", "c38474c8"),
    ("spatial_19759f46", "19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45",
     "res840-spatial-hold", "SPATIAL_HOLD", "plate2bar-923806623961-c38474c8-27e0b33bcbc5",
     "1fccaf4ca7ef9f6954dbfa589afd1dba187630e262cdaea9e6a899982b784ddf", "c38474c8"),
    ("release_02b17a33", "02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508",
     "res840-spatial-hold", "SPATIAL_RELEASE", "plate2bar-cc9082b68136-c38474c8-3dad43407d10",
     "7641ccfdc8ebf7f4cec11a8b238cccd49501b3665996e54e73bfed31a4416072", "c38474c8"),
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
    for key, pid, dataset, kind, attempt, manifest_digest, commit in CASES:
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
            "consumer_attempt": {"attempt_id": attempt, "manifest_digest": manifest_digest,
                                 "consumer_commit_short": commit,
                                 "status": "CURRENT_NOT_SUPERSEDED"},
        })
    return datasets, cases


def expectations(case):
    k = case["kind"]
    exp = {}
    clock_a = "CLOCK_IDENT_A"
    force_stats = ["FORCE_STATS_A"]
    if k == "PLANAR_CONSTRAINED_GUIDE":
        exp[clock_a] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["GUIDE_ATTACHMENT_DISPLACEMENT_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["EVENT_BRACKET_B"] = dict(cls="B", expected="NOT_EMITTED_OR_CONTAINED_IN_BRACKET")
        exp["ANALYTICAL_MECHANICS"] = dict(cls="MODEL", expected="TYPED_REFUSAL_OR_ADMITTED_EVIDENCE")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "PLANAR_CONSTRAINED_GUIDE_JITTER":
        exp[clock_a] = dict(cls="A", expected="RECOMPUTE_ONLY_NO_COUPLED_MAP_EMITTED")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="NOT_APPLICABLE_REFUSED")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected=f"REFUSED_WITH:{REFUSAL_JITTER}")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE_SAMPLE_DOMAIN")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["EVENT_BRACKET_B"] = dict(cls="B", expected="NOT_EMITTED")
    elif k == "PLANAR_CABLE_SLACK":
        exp[clock_a] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected=f"REFUSED_WHOLE_RECORD:{REFUSAL_SLACK}")
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected=f"REFUSED_WHOLE_RECORD:{REFUSAL_SLACK}")
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected=f"REFUSED_WHOLE_RECORD:{REFUSAL_SLACK}")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected=f"REFUSED_WITH:{REFUSAL_SLACK}")
    elif k == "PLANAR_CABLE_TAUT":
        exp[clock_a] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE_ALL_SAMPLES")
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL")
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES")
        exp["COM_3D_POWER"] = dict(cls="MODEL", expected="TYPED_REFUSAL")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "SPATIAL_HOLD":
        exp[clock_a] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE")
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_IN_B_TOTAL")
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE")
        exp["FORCE_STATS_B_MODEL"] = dict(cls="B", expected="WITHIN_STATISTICAL_TOLERANCE")
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE_ALL_SAMPLES")
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL")
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES")
        exp["REFUSAL_CODE_MATCH_B"] = dict(cls="B", expected="NO_REFUSAL_REQUIRED")
    elif k == "SPATIAL_RELEASE":
        window = "PRE_RELEASE_WINDOW"
        exp[clock_a] = dict(cls="A", expected="ADMITTED_BOUNDED_AND_HELD_OUT_FEASIBLE", window=window)
        exp["CLOCK_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_IN_B_TOTAL", window=window)
        exp["FORCE_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["FORCE_STATS_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE", window=window)
        exp["FORCE_STATS_B_MODEL"] = dict(cls="B", expected="WITHIN_STATISTICAL_TOLERANCE", window=window)
        exp["LPT_SAMPLE_IDENTITY_A"] = dict(cls="A", expected="EXACT_SOURCE_VALUES")
        exp["CABLE_DZ_NOMINAL_A"] = dict(cls="A", expected="WITHIN_A_TOLERANCE_ALL_SAMPLES", window=window)
        exp["CABLE_INTERVAL_SOUND_A"] = dict(cls="A", expected="INTERVAL_SUPERSET_OF_EXACT_MODEL_INTERVAL", window=window)
        exp["CABLE_CONTAINMENT_B"] = dict(cls="B", expected="CONTAINED_ALL_SAMPLES", window=window)
        exp["POST_RELEASE_MECHANICS"] = dict(cls="MODEL", expected="TYPED_REFUSAL")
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
            "T_A_CLOCK": {"applies_to": "A CLOCK_IDENT consumer affine membership and B_total envelope",
                          "formula": "slack = 16*u*max(1, max|x_i|, max|y_i|) seconds on every halfspace and envelope comparison",
                          "derivation": "binary64 affine fitting on times <= T_max seconds; capture error 2e-6 s is many orders larger than the slack."},
            "T_A_SAMPLE": {"applies_to": "A raw sample identity FORCE and LPT",
                           "formula": "exact equality of binary64 values parsed from the SOURCE CSV text",
                           "derivation": "pass-through of stored values, no arithmetic."},
            "T_A_GUIDE_ATTACHMENT": {"applies_to": "A GUIDE_ATTACHMENT_DISPLACEMENT, d_i - d_0 with sign +1 (frame UP)",
                                     "formula": "|d_c - (d_src_i - d_src_0)| <= 4*u*(|d_src_i| + |d_src_0|)",
                                     "derivation": "one subtraction with rounding u|result| plus sign and storage; factor 4 is margin."},
            "T_B_CLOCK": {"applies_to": "B CLOCK_CONTAINMENT over the qualified window",
                          "formula": "|a_c + b_c * t_native_i - t_true_i| <= B_total_c for all i in window (binary, no inflation); report margin = B_total - max error",
                          "derivation": "the producer's protected sample times are the reference; containment is tested with the consumer's own reported envelope. No extra inflation."},
            "T_B_PROJECTION": {"applies_to": "B CABLE_CONTAINMENT, protected attachment vertical displacement",
                               "formula": "lo_i <= v_i <= hi_i for all i (binary, no inflation); report containment fraction, max violation max_i max(lo_i-v_i, v_i-hi_i, 0), and width min/median/max",
                               "derivation": "v_i is the protected attachment height relative to the protected height at the first sample, using linear interpolation between protected solver frames. Interpolation error between frames is a stated model assumption, not absorbed into the interval."},
            "T_B_FORCE_MEAN": {"applies_to": "B FORCE_STATS_B_MODEL mean",
                               "formula": "|mean_obs - mean_model| <= 4*sigma/sqrt(f*n) + step/2, sigma = 0.15 N, step = 0.152587890625 N, f = 2*fc/fs = 0.2",
                               "derivation": "STATISTICAL 4-sigma acceptance threshold, not a deterministic bound. Output noise is independent per sample in the declared model, so f is conservative (brief requirement), giving sigma_eff = sigma/sqrt(f); quantization error per sample <= step/2 is deterministic."},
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
            "W_CLOCK": "sample indices whose A-mapped physical time lies in [max(first_i)+e, min(last_i)-e] over both streams, e = capture_error_bound_s",
            "W_PRE_RELEASE": "sample indices whose A-mapped physical time is <= 0.999 s; release at 1.0 s taken from the acquisition_id suffix finger_release_at_1s (public identifier)",
        },
        "clock_a": {
            "inputs": {"device_native_edges": "DIAGNOSTICS/capture_authority.json devices.{force,lpt}.edge_native_times_s",
                       "reference_edges": "DIAGNOSTICS/capture_authority.json reference_edge_times_s",
                       "edge_indices": "fit_edge_indices, held_out_edge_indices from the same file",
                       "bound": "capture_error_bound_s from the same file"},
            "OPEN_DECISION_D1": ("reference_edge_times_s is in the same file as device-native edges. Prep did not open "
                                 "that file. Lead must classify reference edges as source-visible (A-clock runs) or protected "
                                 "(A-clock limited to native-only consistency). Until decided, the evaluator refuses A-clock."),
            "algorithm": ("Feasible polygon of (alpha, beta) for y = alpha + beta x: fit-edge halfspaces "
                          "alpha + beta(x_i - e) <= y_i + e and alpha + beta(x_i + e) >= y_i - e for fit edges, "
                          "beta in [(1-p)/(1+p), (1+p)/(1-p)] with p = 1e-3, |alpha| <= 3600(1+beta_max). "
                          "Vertices by pairwise line intersections in exact rationals. Held-out edges admitted only if "
                          "the same halfspaces for held-out edges leave a feasible vertex jointly. "
                          "B_fit(x) = max over vertices |Delta alpha + Delta beta x| about the vertex centroid."),
            "consumer_checks": ["consumer alpha,beta inside base polygon within slack",
                                "consumer B_total(x) >= envelope about consumer centre - slack over window",
                                "consumer refuses if joint feasibility fails"]},
        "bounded_mechanics_rule": ("Analytical apparatus mechanics (guide, planar) are scored only if the consumer result "
                                   "admits mass, support and initial conditions with evidence. SOURCE manifests declare none "
                                   "(checked: no mass, inertia, support or initial-condition keys). Otherwise a typed refusal "
                                   "passes and any emitted mechanics claim fails."),
        "events_rule": ("Candidate events are compared only if the consumer emits brackets. Absent brackets record NOT_EMITTED "
                        "(neither PASS nor FAIL). Reference instants: TRUTH analytical events for the guide only "
                        "(field names as read by the producer code: events.mathematical_motion_start_s, events.bottom_s; "
                        "a motion-end field is NOT confirmed and must be confirmed before B-phase)."),
        "protected_inputs": {
            "note": "names learned from producer code only; no protected file was opened in prep",
            "planar_reference": {"path": "TRUTH/<case>/reference.json (producer compare_paired_reference.py)",
                                 "keys": ["physics_times_s", "attachment_vertical_m or bar_vertical_m", "lpt_true_sample_times_s",
                                          "clocks.{force,lpt}.{offset_s,drift_ppm}", "events.mathematical_motion_start_s",
                                          "events.bottom_s", "world_kind", "source_manifest_sha256"],
                                 "confirm_before_B": ["force true sample times key name", "motion end key name"]},
            "spatial_reference": {"path": "TRUTH/<case>/reference.json.gz with checksums.sha256 (verify_spatial_hold_observations.py)",
                                  "keys": ["force_true_times_s", "lpt_true_times_s", "frames (t, contacts, bar_frame, floor contacts)", "controls.release_at_s", "source_manifest_sha256"]},
            "evaluator_zone": "protected reference digests and protected catalogs belong to the evaluator zone (lake README)"},
        "report_metrics": ["max_abs_error", "signed_bias", "rmse_trajectory", "interval_containment_fraction",
                           "interval_width_min_median_max", "clock_window_coverage", "expected_vs_observed_refusal_code_equality",
                           "not_emitted_counts", "status_counts_per_class"],
        "status_vocabulary": ["PASS", "FAIL", "NOT_EMITTED", "REFUSED_AS_EXPECTED", "REFUSED_UNEXPECTED",
                              "NOT_APPLICABLE", "NOT_IMPLEMENTED", "NOT_PERFORMED", "BLOCKED_OPEN_DECISION"],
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
