"""Generate evaluation/res908/spec-v2.json (RULES ONLY) and spec-v2.sha256 (RES908-EVALUATION-SPEC-2.0).

The spec holds rules and public identities. It holds no consumer pins: those live in cohort-pins-v2.json, which
pin_cohort.py writes. spec_rules_sha256 is the canonical digest of this file excluding that field.

Reads spec-v1.json (read-only) and public lake package declarations and SOURCE manifests. Never opens TRUTH or
protected/. Run from the worktree root:
    <venv python> -m evaluation.res908.make_spec_v2
"""

import hashlib
import json
from pathlib import Path

from . import evaluate_v2 as E2
from . import model_reference as MR
from . import references_v2 as V
from . import truth_normalizer as TN

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
V1_PATH = HERE / "spec-v1.json"
V2_PATH = HERE / "spec-v2.json"
V2_HASH_PATH = HERE / "spec-v2.sha256"
PILOT_CONFIG = REPO_ROOT / "docs/i3/RES524_PILOT_CONFIG.json"
LAKE_ROOT = E2.LAKE_ROOT_DEFAULT

# Full 40-hex producer revisions. Steward catalog field producer_revision (lead message) and public git objects.
PRODUCER_REVISION_BY_KIND = {
    "PLANAR_CONSTRAINED_GUIDE": "9732c84e1737e5e52ec436799a31c439324770e0",
    "PLANAR_CONSTRAINED_GUIDE_JITTER": "9732c84e1737e5e52ec436799a31c439324770e0",
    "PLANAR_CABLE_TAUT": "9732c84e1737e5e52ec436799a31c439324770e0",
    "PLANAR_CABLE_SLACK": "9732c84e1737e5e52ec436799a31c439324770e0",
    "SPATIAL_HOLD": "2553b36f38bad7307d429d58950b7c6ee61a3afc",
    "SPATIAL_RELEASE": "2553b36f38bad7307d429d58950b7c6ee61a3afc",
}
PROTOCOL_EVIDENCE = {
    "guide_827b4359": {"protocol": "guided_vertical", "trial_id": "trial-00000524-0000",
                       "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[0] (seed 524, index 0)"},
    "jitter_9f0b6d0a": {"protocol": "guided_vertical", "trial_id": "trial-00000524-0002",
                        "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[2] (seed 524, index 2, jitter_sd_s 5e-6)"},
    "taut_bd2bd8c0": {"protocol": "deadlift", "trial_id": "trial-00000524-0001",
                      "evidence": "docs/i3/RES524_PILOT_CONFIG.json cases[1] (seed 524, index 1)"},
    "slack_bce24d2c": {"protocol": "deadlift", "trial_id": "trial-00000525-0000",
                       "evidence": "scripts/execute_res524_pilot.py:22-23 SLACK (seed 525, --protocol deadlift)"},
    "spatial_ea5349b7": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "evidence": "scripts/export_spatial_hold_observations.py"},
    "spatial_bff17ec3": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "evidence": "scripts/export_spatial_hold_observations.py"},
    "spatial_19759f46": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "evidence": "scripts/export_spatial_hold_observations.py"},
    "release_02b17a33": {"protocol": "SPATIAL_OBSERVATION_EXPORT", "evidence": "scripts/export_spatial_hold_observations.py"},
}
FAMILY_STATEMENT = (
    "Family-wise control: alpha = 1e-3 over M = 36 statistical FORCE comparisons (4 spatial cases x 3 channels x "
    "3 metrics), counted whether or not the consumer emits the quantity. Mean and integral z = Phi^-1(1 - alpha/(2M)); "
    "peak z = Phi^-1(1 - alpha/(2 M n)) (union bound over the n samples). The union bound holds under dependence.")
NOISE_SEED_DISCLOSURE = (
    "All four spatial cases use the producer's fixed noise seeds (acquire_force default seed 11 for FORCE; the "
    "inclinometer and LPT seeds are fixed in the same export). Their noise sequences are identical across cases, so "
    "the statistical outcomes are correlated. The family-wise bound does not require independence; the correlation "
    "makes the empirical false-FAIL rate lower than the bound, not higher.")


def _lake_public_binding(case):
    from biosyngen_benchmark.lake import Lake
    d = case["dataset"]
    pkg = Lake(LAKE_ROOT).get_package(d["dataset_id"], d["version"], case["package_id"])
    return {"acquisition_id": pkg["acquisition_id"], "generation_receipt_sha256": pkg["generation_receipt"]}


def _case_id(case, manifest_bytes):
    if case["kind"].startswith("PLANAR"):
        return case["identity"]["trial_id"]
    return json.loads(manifest_bytes.decode("utf-8"))["case_id"]


def build_spec_v2(v1):
    cases = []
    for case in v1["cases"]:
        kind = case["kind"]
        spatial = kind in ("SPATIAL_HOLD", "SPATIAL_RELEASE")
        flags = dict(spatial=spatial, jitter=kind == "PLANAR_CONSTRAINED_GUIDE_JITTER", slack=kind == "PLANAR_CABLE_SLACK")
        expected = sorted(list(p) for p in V.refusal_expectation(**flags))
        manifest = Path(LAKE_ROOT, "source/objects/sha256", case["source_manifest"]["sha256"][:2],
                        case["source_manifest"]["sha256"]).read_bytes()
        binding = _lake_public_binding({"dataset": case["dataset"], "package_id": case["package_id"]})
        cases.append({
            "case_key": case["case_key"], "kind": kind, "package_id": case["package_id"],
            "dataset": case["dataset"], "case_id": _case_id(case, manifest),
            "acquisition_id": case["acquisition_id"],
            "public_binding": binding,
            "producer_revision": PRODUCER_REVISION_BY_KIND[kind],
            "identity": case["identity"], "source_manifest": case["source_manifest"],
            "source_streams": case["source_streams"], "capture_evidence": case["capture_evidence"],
            "geometry_witness": case["geometry_witness"], "slack_refusal_evidence": case["slack_refusal_evidence"],
            "expected_refusals": expected, "refusal_flags": flags, "release_window": kind == "SPATIAL_RELEASE",
            "producer_protocol": PROTOCOL_EVIDENCE[case["case_key"]]["protocol"],
            "protocol_evidence": {**PROTOCOL_EVIDENCE[case["case_key"]],
                                  "pilot_config_sha256": hashlib.sha256(PILOT_CONFIG.read_bytes()).hexdigest()
                                  if case["case_key"] in ("guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0") else None},
        })
    sup = [{"name": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in sorted(Path(LAKE_ROOT, "results/plate2bar/SUPERSESSION").glob("*.json"))]
    spec = {
        "schema": "RES908-EVALUATION-SPEC-2.0",
        "rules_revision": "2.0.1",
        "superseded_rules_digests": {
            "2.0": "11b144c57e37ba90b4cd05f89549402d730b6bf9abb4349d80fdbdb0ee188911",
            "reason": "identity rule defect: projection_id was cohort-shared; corrected to per-case (see ADJUDICATION-v1-to-v2.md, post-freeze identity-rule correction). No tolerance, threshold or expected outcome changed.",
        },
        "issue": "RES-908",
        "spec_status": "RULES_CANDIDATE_FOR_LEAD_FREEZE",
        "derived_from": {"spec": "spec-v1.json", "spec_sha256": v1["spec_sha256"], "v1_status": "PRESERVED_UNCHANGED"},
        "claim_ceiling": v1["claim_ceiling"],
        "claim_statement": v1["claim_statement"],
        "not_claimed": v1["not_claimed"],
        "comparison_classes": v1["comparison_classes"],
        "producer": {"repository": "BioSynGenBenchmark",
                     "revision_by_package_kind": PRODUCER_REVISION_BY_KIND,
                     "revision_source": "steward catalog producer_revision (40-hex, lead message); the spatial replay is 2553b36 and the planar execution is 9732c84",
                     "producer_binding": E2.PRODUCER_BINDING,
                     "producer_binding_rule": "at Phase B the imported producer files must match these digests after CRLF to LF normalization, and numpy/scipy must match the public spatial SOURCE record"},
        "consumer": {"repository": "plate2bar-instrument",
                     "pins_file": "cohort-pins-v2.json", "pins_sha_file": "cohort-pins-v2.sha256",
                     "publication_log": "cohort-publication-log-v2.jsonl",
                     "rule": "the consumer revision, native build, image id, the per-case projection id and the cohort projection policy are NOT in these rules; they are pinned in cohort-pins-v2.json and verified against the published bundles in Phase A and Phase B"},
        "cohort_pins": {
            "fields_not_in_rules": ["cases[].consumer_attempt_id (pinned, per case)", "cases[].projection_id (pinned, per case)",
                                    "consumer.consumer_revision", "consumer.native_build", "consumer.image_id",
                                    "consumer.projection_policy (cohort-shared dict, canonical JSON comparison)"],
            "rule": "pin_cohort.py writes only cohort-pins-v2.json, its sha file and the publication log copy; it never alters a rule field; the pins are bound to spec_rules_sha256",
        },
        "admission": {
            "status_on_failure": "REFUSED_ADMISSION",
            "rules": [
                "the pins file must exist, be bound to spec_rules_sha256, match its sha file, and reference the committed publication log",
                "pins must be complete: no placeholder for any attempt id or pinned field",
                "every case: attempt id, package id, SOURCE manifest sha256 (consumption.json original digest) equal the pins and the spec",
                "one consumer_revision, one native_extension_sha256, one image_id and one projection_policy (canonical JSON) across the cohort, equal to the pins; projection_id equal to the case's own pin (per bundle, not cohort-shared)",
                "isolation.json present with exactly image_id, docker_argv_sha256, probe_summary_sha256, probe_passed, native_extension_sha256, projection_id, projection_policy; probe_passed true; native sha equal to native.json; projection_id equal to the case pin",
                "no attempt listed as superseded_attempt_id in any results/plate2bar/SUPERSESSION index entry (digest-verified objects)",
            ],
            "supersession_index_files": sup,
            "phase_b": "Phase B runs the same admission against the published bundles (get-result) before any protected file is opened",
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
            "B_fit": "max over feasible polygon vertices (alpha,beta) of |(alpha-alpha_n)+(beta-beta_n)x| at both declared LPT window ends (convex, ends suffice); this is the envelope about the endpoint nominal",
            "window_end_note": "the consumer window ends are binary64 values of max(x0, lpt_first) and min(x3, lpt_last); B_fit is recomputed at those binary64 ends, which are the consumer's own values",
            "checks": [
                "consumer nominal_alpha and nominal_beta (num/den) equal the exact endpoint-derived values",
                "consumer polygon vertices (beta, alpha) num/den equal the exact vertex set",
                "beta_interval: num/den exact equality with [beta_min, beta_max], or a binary64 pair containing it (lo <= beta_min, hi >= beta_max); never equality",
                "receipt components B_fit at both window ends: exact <= consumer <= exact(1+16u) (+2^-1022); consumer is an upper bound",
                "consumer B_total components dominate the sum of B_fit, B_model, B_sample, B_num within 16u",
                "max_bound_s equals the larger of the two window-end B_total components",
                "declared LPT window lies inside the SOURCE LPT native time range",
            ],
            "capture_authority": "reference_* keys are never read; allowlist extraction from DIAGNOSTICS/capture_authority.json",
        },
        "clock_b": {
            "statement": "TRUE_RELATIVE_MAP_CONTAINED_IN_B_TOTAL",
            "rule": "for every LPT native sample in the declared window: |(alpha_c + beta_c x) - y_true(x)| <= B_total, with alpha_c, beta_c the consumer nominal (num/den) and B_total the consumer max_bound_s",
            "protected_inputs": "normalized reference clocks.lpt and clocks.force (offset_s, drift_ppm); rate = 1 + drift_ppm*1e-6",
            "physical_time_claim": "NOT_CLAIMED (relative device map only)",
        },
        "cable": {
            "zero_identity": "the consumer acquired zero is the first SOURCE row (sample_index equal to the public declaration: planar operator_notes observed_encoder_zero_sample_index, spatial lpt.zero.index). Protected displacements are re-zeroed at that sample, and a mismatch is a typed NOT_EMITTED.",
            "nominal_estimator": "CABLE_NOMINAL_CLAMPED_POLAR_V1: dz_i = L_i*cos(clamp(theta_i,0,pi)) - L_0*cos(clamp(theta_0,0,pi)), with L_0 and theta_0 at the acquired zero",
            "nominal_checks": [
                "every angle.csv sample: clamping only when theta is outside [0,pi] and inside [-w, pi+w], w = b_theta + q_theta/2; a sample outside [-w, pi+w] is a FAIL",
                "zero sample exact: consumer dz_0 = 0 and interval [0,0]",
                "T_A_CABLE_NOMINAL_CLAMPED_V1 per sample against the exact-rational enclosure midpoint",
            ],
            "interval_model": "L in [max(0, ell - q/2), ell + q] (floor quantization plus bounded residual slack excess q/2 on non-slack samples); theta in [max(0, theta_hat - w), min(pi, theta_hat + w)], w = b_theta + q_theta/2; H = L cos theta by corner products over cos enclosures; dz_i = H_i - H_0 interval, dz_0 = [0,0]",
            "interval_check": "consumer lower <= exact lower + tol and consumer upper >= exact upper - tol (soundness), tol = T_A_CABLE_INTERVAL_V2; report width ratio",
            "producer_note": "Observed on the 17437d00 consumer: cable_projection intervals match the approved model to about 1e-9 m on sampled taut, spatial and release rows, and are sound. The producer-side planar reconstruct_vertical (biosyngen/i2/cable_geometry.py::_height_interval) uses [ell, ell+q], narrower below than the approved model; that code is not the consumer output and is recorded as a finding, not as a consumer failure.",
            "slack_samples": "a non-slack sample has spool - length <= q/2 (slack flag is spool > length + q/2)",
            "slack_refusal": "the product code CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED is the only accepted slack projection refusal; DIAGNOSTICS/slack_refusal.json is digest-verified and must name that code",
            "out_of_domain": "an inclination outside [-w, pi+w] is a FAIL row (OUTSIDE_UNCERTAINTY_DOMAIN), not an exception",
        },
        "force_b": {
            "noise_model": "per-sample independent Gaussian noise added AFTER the causal Butterworth filter, per channel, then ADC round-to-nearest (biosyngen/spatial/force_acquisition.py:78-82)",
            "sigma_n": {"spatial": "SOURCE force.noise_sd_n = 0.15 N per channel (public)",
                        "planar": "SOURCE operator_notes force_front_end noise_sd for the FZ channel (paired_export.py:291); public. Planar FORCE is not compared (see model_reference.planar)"},
            "adc_and_saturation": "step from the public SOURCE declaration (spatial force.adc_step_n; planar adc_range[1]/2^(adc_bits-1)); if the public saturation list is not empty, every FORCE statistical row is NOT_EMITTED with reason SATURATION_PRESENT",
            "statistics": {"mean": "|mean_c - mean_model| <= z*sigma_eff/sqrt(n) + step_eff/2 + 0", "peak": "|peak_c - peak_model| <= z_peak*sigma_eff + step_eff/2 + 0", "integral": "|I_c - I_model| <= z*sigma_eff*sqrt(sum w^2) + step_eff/2*sum w + 0"},
            "family_wise": FAMILY_STATEMENT,
            "z_family_value": V.Z_FAMILY,
            "M_family": V.M_FAMILY,
            "sigma_eff_and_step_eff": "left and right: sigma and step; total: sigma_eff = sqrt(sigL^2+sigR^2), step_eff = 2*step",
            "model_discrepancy_allowance_N": "0: the reference is MODEL_REFERENCE_NOISELESS_V1 built with the producer's own instrument model at the same instants; the consumer implements that model, so no discrepancy term is added",
            "noise_seed_disclosure": NOISE_SEED_DISCLOSURE,
            "labels": "all B FORCE results are STATISTICAL; the integral is NOMINAL_GRID_NOT_PHYSICAL_TIME",
        },
        "model_reference": {
            "name": MR.NAME,
            "applies_to": ["SPATIAL_HOLD", "SPATIAL_RELEASE"],
            "producer_code_refs": MR.CODE_REFS,
            "construction": "latent per-plate loads from routing (export_spatial_hold_observations.py:46,49-52) -> analog_bin_average -> causal Butterworth with lfilter_zi initial state -> np.interp at the protected TRUE force instants; noise_sd_n = 0; ADC not applied",
            "exact_mirror": "after ADC rounding, the model equals the producer acquire_force(noise_sd_n=0) output exactly (test asserts bit equality)",
            "same_sample_identity": "SOURCE force.csv sample_index; instants = force_true_times_s[sample_index]",
            "informational": {"label": "INSTRUMENT_MODEL_DISCREPANCY_INFORMATIONAL", "verdict": "NONE_NOT_A_CHECK",
                              "committed": False, "content": "model minus latent mean and integral; kept in the protected outputs only"},
            "planar": "MODEL_DOMAIN_MISMATCH_NOT_COMPARED: the planar truth carries per-contact support forces (support_intervals.csv), but the planar instrument chain (DualPlate gains and offset, cross-talk, 250 Hz filter, per-plate routing, noise, ADC) is not reproducible from the truth alone without re-running the world; not compared",
        },
        "verdict_rule": {
            "rows": "every applicable A and B row, flattened per channel and metric",
            "case_PASS": "only if every applicable row is PASS",
            "case_FAIL": "any applicable row FAIL",
            "case_INCOMPLETE": "otherwise (any NOT_EMITTED, BLOCKED or typed NOT_EMITTED among applicable rows)",
            "limitations": "NOT_APPLICABLE, MODEL_DOMAIN_MISMATCH_NOT_COMPARED, NOT_WRITTEN and INFORMATIONAL_NOT_CLAIMED are listed separately and are never counted as PASS",
            "receipt_disposition": "the EvaluationReceipt disposition is the case verdict: PROTECTED_CASE_PASS, PROTECTED_CASE_FAIL or PROTECTED_CASE_INCOMPLETE",
        },
        "release_rows": {
            "pre_release_window": "samples whose TRUE physical time is below release_at_s; FORCE samples are selected by force_true_times_s[sample_index] and LPT samples by lpt_true_times_s[sample_index]; contiguous prefix",
            "verdict_row": "CABLE_CONTAINMENT_B_PRE_RELEASE carries the release verdict; CABLE_CONTAINMENT_B (full record) is reported as a limitation (samples after release are outside the release claim)",
            "force_row": "FORCE_STATS_B_PRE_RELEASE is NOT_EMITTED: the consumer emits full-window statistics only",
        },
        "refusal_table": {
            "rule": "exact set equality of emitted (code, scope) pairs in refusal.json with cases[].expected_refusals; any missing or unexpected pair is FAIL",
            "common_scopes": list(V.COMMON_SCOPES),
            "slack_correspondence": V.SLACK_CODE_CORRESPONDENCE,
            "slack_check": "slack_bce24d2c must emit the product code, SOURCE angle.csv must contain slack=1 samples, the public slack evidence must verify, and no vertical payload may be emitted",
            "spatial_processing": "PROCESSING_STATE_UNSUPPORTED on product_automatic_analysis is CORRECT for the manufactured filtered FORCE label only; observation-domain FORCE results must still be present",
        },
        "windows": {
            "A_FULL_RECORD": "all SOURCE sample indices; observation-domain verification, no protected time",
            "B_PRE_RELEASE": "see release_rows",
        },
        "protected_custody": {
            "index": "protected/references/<package_id>.json = {kind: ProtectedReferenceIndex, package_id, catalog_sha256}; read through the lake link and reparse guard",
            "catalog": "protected/objects/sha256/<hh>/<catalog_sha256> = ProtectedReferenceCatalog {kind, package_id, case_id, acquisition_id, source_manifest_sha256, generation_receipt_sha256, producer_revision, files[{role, original_relative_path, sha256, bytes, media_type}]}",
            "catalog_binding": "catalog.case_id, acquisition_id, source_manifest_sha256, generation_receipt_sha256 and producer_revision must equal the case rules (public_binding and producer_revision). Any mismatch refuses the case.",
            "files": "each files[] entry at protected/objects/sha256/<hh>/<sha256>, verified by sha256 and byte length; original_relative_path must be TRUTH/<case_id>/<file>",
            "roles_by_kind": {k: list(v) for k, v in TN.ROLES_BY_KIND.items()},
            "selection": "by role name only; every role listed for the kind must be present",
            "normalizer": {"id": TN.NORMALIZER_ID, "version": TN.NORMALIZER_VERSION,
                           "writer_code_refs": TN.WRITER_CODE_REFS,
                           "comparability_by_kind": TN.COMPARABILITY,
                           "checksum_rule": "truth-checksums lists bare names (paired_export.py:345-346; spatial script 127-128); each catalog file matches its basename and digest",
                           "planar_binding": "reference.json source_manifest_sha256 must equal the SOURCE manifest digest (paired_export.py:322-323)",
                           "rule": "Phase B compares only comparisons labelled COMPARABLE; every other label is reported, never computed"},
            "receipt_binding": "EvaluationReceipt.protected_reference = catalog_sha256; result_bundle = the result PublicationReceipt manifest",
        },
        "phase_gate": {
            "A": "run_phase_a_v2: materialize the rules with the pins file; admission against the published bundles; no protected file is read",
            "B": ("run_phase_b_v2: refuses unless RES908_PROTECTED_PHASE=1, the expected rules digest equals spec_rules_sha256, "
                  "RES908_V2_FROZEN_BY_LEAD equals spec_rules_sha256, the pins verify (bound to the rules, sha file, publication log), "
                  "the producer binding holds, and the full Phase A admission against the published bundles is ADMITTED. Only then is any protected file opened."),
        },
        "outputs": {
            "protected_run_dir": "evaluation/res908/protected-run/ (git-ignored): outcomes with reference values, receipts, and the full case verdicts",
            "lake_publication": "EvaluationReceipt, specification and outcomes via publish-evaluation (lake evaluations/protected zone)",
            "committed_summary": "evaluation/res908/results-v2/phase-b-summary-v2.json: per-quantity verdicts, counts, tolerance formula names and non-protected identities only; no reference statistics, margins, discrepancies or arrays; the summary test asserts it has no float values",
        },
        "publication": {
            "receipt": "EvaluationReceipt exchange-v1 fields: execution_id, specification (file-byte sha256 of spec-v2.json), result_bundle (result PublicationReceipt manifest), protected_reference (catalog sha), outcomes (file-byte sha), disposition (the case verdict)",
            "command": "python -m scripts.biomechanics_lake --root LAKE publish-evaluation ATTEMPT RECEIPT SPEC OUTCOMES",
            "readback": "read the PublicationReceipt, the EvaluationReceipt object, and specification and outcomes objects from protected/objects and compare bytes",
        },
        "new_consumer_outputs": {
            "status": "NOT_VERIFIED_IN_EXISTING_BUNDLES",
            "expected": [
                "bilateral TOTAL FORCE mean, peak, integral (A exact recomputation on the same samples)",
                "paired-path FORCE observation results for guide and jitter (jitter integral labelled NOMINAL_GRID_NOT_PHYSICAL_TIME)",
                "bounded clock receipts for taut and slack",
                "guide attachment displacement d_i - d_0 (A exact)",
                "observation identity records (A recomputed: sample_index first, last, count, gaps, canonical binary64 hashes of time and channel columns)",
            ],
            "extraction": "adapter methods raise NotEmitted until a bundle carries the key; no value is computed from consumer data",
        },
        "blindness_disclosure": "The guide (827b4359) clock B comparison is not blind with respect to producer clock parameters. The public SOURCE manifests of the planar packages contain producer drift and offset parameters (synchronization.stream_mappings.{force,lpt}.offset_s and drift_scale), and the planar operator_notes contain the front-end noise_sd and filter cutoff. The consumer does not see these after projection 1.2, per the lead's statement, but they remain in the public packages. Not a blind benchmark.",
        "known_development_controls": "The eight packages are known development controls of manufactured producer models. They are not a blind benchmark, population validation, biological validation, real paired force/LPT validation, or physical/measurement (C2+) evidence.",
        "status_vocabulary": v1["status_vocabulary"] + ["REFUSED_ADMISSION", "REFUSED_PROTECTED_CUSTODY", "STATISTICAL",
                                                       "NOT_EMITTED_TYPED", "PROTECTED_CASE_PASS", "PROTECTED_CASE_FAIL",
                                                       "PROTECTED_CASE_INCOMPLETE", "OUTSIDE_UNCERTAINTY_DOMAIN"],
        "report_metrics": v1["report_metrics"] + ["containment_fraction", "width_ratio", "family_wise_z"],
        "phase_separation_note": "Phase A (observation domain, no protected time) and Phase B (protected physical-time window) are reported separately.",
    }
    spec["tolerances"] = V2_TOLERANCES
    spec["spec_rules_sha256"] = E2.rules_digest(spec)
    return spec


V2_TOLERANCES = {
    "EXACT": {"applies_to": "refusal codes and pairs, dispositions, identities", "formula": "string equality"},
    "T_A_CLOCK_V2": {
        "applies_to": "A CLOCK_IDENT_A: endpoint nominal, polygon, beta interval, B_fit and B_total components",
        "derivation": "nominal, polygon vertices and the beta interval are exact rationals from the binary64 capture edges, compared exactly. Consumer binary64 B_fit and B_total are upper bounds rounded toward +inf, allowance 16u relative. The beta binary64 interval may be wider than exact and must contain it. The relative map is not physical SI time.",
        "formula": "nominal_alpha, nominal_beta: num/den exact equality; polygon vertex set (beta, alpha) num/den exact equality; beta: num/den exact equality, or binary64 pair with lo <= beta_min and hi >= beta_max; per window end: B_fit_exact <= B_fit_c <= B_fit_exact(1+16u) + 2^-1022; B_total_c(1+16u) >= B_fit_c + B_model_c + B_sample_c + B_num_c; max_bound_s == max of the two window-end B_total_c; declared window inside SOURCE LPT range"},
    "T_A_CABLE_NOMINAL_CLAMPED_V1": {
        "applies_to": "A CABLE_NOMINAL_CLAMPED_POLAR_V1 dz_i = L_i cos(clamp(theta_i,0,pi)) - L_0 cos(clamp(theta_0,0,pi))",
        "derivation": "binary64 cosine error <= 2u; product and subtraction about 3u per term; exact enclosure midpoints below 2^-79; clamp to PI_HI changes cos by under 1e-28.",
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
                  "formula": "for every LPT native sample x in the declared window: y_true(x) = oF + rF*(x - oL)/rL, rate r = 1 + drift_ppm*1e-6; require |(alpha_c + beta_c*x) - y_true(x)| <= B_total_c, exact Fraction arithmetic, no inflation; fewer than two window samples is NOT_EMITTED"},
    "T_B_FORCE_MEAN_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL mean per plate and total (spatial only, against MODEL_REFERENCE_NOISELESS_V1)",
        "derivation": "STATISTICAL, family-wise (see force_b.family_wise). Independent noise per sample and channel; quantization at most step/2 per sample and channel.",
        "formula": "|mean_c - mean_model| <= Z_FAMILY*sigma_eff/sqrt(n) + step_eff/2 + 0, Z_FAMILY = Phi^-1(1 - 1e-3/(2*36)); left/right sigma_eff = sigma, step_eff = step; total sigma_eff = sqrt(sL^2+sR^2), step_eff = 2*step; sigma = SOURCE noise_sd_n = 0.15 N"},
    "T_B_FORCE_PEAK_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL peak per plate and total (spatial only)",
        "derivation": "STATISTICAL, family-wise. |max|y_k| - max|r_k|| <= max_k|noise_k + quant_k| over the same n instants; union bound over n samples inside the family.",
        "formula": "|peak_c - peak_model| <= z_peak*sigma_eff + step_eff/2 + 0, z_peak = Phi^-1(1 - 1e-3/(2*36*n))"},
    "T_B_FORCE_INTEGRAL_STAT": {
        "applies_to": "B FORCE_STATS_B_MODEL trapezoid integral on the native (nominal) grid, per plate and total (spatial only)",
        "derivation": "STATISTICAL, family-wise. The integral is a linear combination of independent noise terms; labelled NOMINAL_GRID_NOT_PHYSICAL_TIME.",
        "formula": "|I_c - I_model| <= Z_FAMILY*sigma_eff*sqrt(sum_k w_k^2) + (step_eff/2)*sum_k w_k + 0, w_k = native trapezoid weights"},
    "T_B_PROJECTION": {"applies_to": "B CABLE_CONTAINMENT, protected attachment vertical displacement re-zeroed at the acquired zero",
                       "derivation": "v_i is the protected attachment height relative to the height at the acquired-zero sample, from linear interpolation of protected frames (truth_normalizer.py). No discrepancy allowance; timing is the reference instant of the observed sample.",
                       "formula": "lo_i <= v_i <= hi_i for every SOURCE sample index i (binary); report containment fraction, max violation, width min/median/max; empty window is NOT_EMITTED"},
    "T_B_EVENT": {"applies_to": "B EVENT_BRACKET (guide and jitter events, when emitted)",
                  "formula": "NOT_EMITTED: bracket units are undeclared, so no comparison is defined"},
}


def write_spec_v2(spec):
    data = E2.E.canonical_bytes(spec)
    V2_PATH.write_bytes(data)
    V2_HASH_PATH.write_text(f"{spec['spec_rules_sha256']}  spec-v2.json\n", encoding="ascii", newline="\n")
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    v1 = json.loads(V1_PATH.read_bytes().decode("utf-8"))
    spec = build_spec_v2(v1)
    print("spec_rules_sha256", spec["spec_rules_sha256"])
    print("file_sha256", write_spec_v2(spec))
