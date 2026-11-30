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


def _attempt_for(package_id):
    for key, attempt in PINNED_ATTEMPTS.items():
        if package_id.startswith(key):
            return attempt
    raise KeyError(package_id)


def _case_flags(case):
    kind = case["kind"]
    return dict(spatial=kind in ("SPATIAL_HOLD", "SPATIAL_RELEASE"),
                jitter=kind == "PLANAR_CONSTRAINED_GUIDE_JITTER",
                slack=kind == "PLANAR_CABLE_SLACK")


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
            "consumer_attempt_id": _attempt_for(pkg),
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
        "producer": v1["producer"],
        "consumer": {"repository": "plate2bar-instrument", "consumer_revision": CONSUMER_REVISION,
                     "native_build": "single identity required across the cohort, first record is not authority",
                     "image_identity": "NOT_PRESENT_IN_CURRENT_BUNDLES: no image digest key found; not gated"},
        "admission": {
            "status_on_failure": "REFUSED_ADMISSION",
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
            "polygon": v1["clock_a"]["algorithm"],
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
        "tolerances": {k: v for k, v in v1["tolerances"].items()},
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
