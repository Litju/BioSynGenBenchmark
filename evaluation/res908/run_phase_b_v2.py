"""RES-908 v2 Phase B (protected reference conformance, class B). NOT EXECUTED in prep.

Refused unless RES908_PROTECTED_PHASE=1, the expected spec sha256 equals the in-file spec_sha256,
the committed spec-v2.sha256 matches, and RES908_V2_FROZEN_BY_LEAD equals the spec sha256.
Only after the lead freezes spec-v2. The protected reference is loaded only through
evaluate_v2.load_protected_reference (index -> catalog -> objects, hash-verified).

Results contain summary statistics only. No protected arrays are written.
"""

import hashlib
import json
import os
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import references as R
from . import references_v2 as V

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results-v2"
FORCE_STEP_N = 5000 / 32768  # ADC step for planar FZ (range 5000) and spatial (range 5000)


def _lpt_window(lpt_times, lo, hi):
    return [t for t in lpt_times if float(lo) <= t <= float(hi)]


def run_case(case, adapter, lake_root, ref):
    """Protected comparisons for one case. ref is the normalized reference (see evaluate_v2.normalized_reference)."""
    key, rows = case["case_key"], {}
    streams = E2.source_streams(lake_root, case)
    manifest = E.load_source_manifest(lake_root, case["source_manifest"])
    lpt_times = streams["lpt"]["time_s"] if "lpt" in streams else []
    force = streams.get("force")

    # Clock B: true relative map inside B_total over the declared LPT window (both ends are samples in window)
    try:
        comp = adapter.clock_components(key)
        window = _lpt_window(lpt_times, comp["window"][0], comp["window"][1])
        rows["CLOCK_CONTAINMENT_B"] = E2.clock_containment_b(
            {"nominal_alpha": comp["nominal_alpha"], "nominal_beta": comp["nominal_beta"]},
            comp["max_bound_s"], window, ref["clocks"])
    except E.NotEmitted as exc:
        rows["CLOCK_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": str(exc)}

    # FORCE statistical B over the full record (both plates and total)
    if force is not None:
        if case["kind"] in ("SPATIAL_HOLD", "SPATIAL_RELEASE"):
            sigma = {"left": manifest["force"]["noise_sd_n"], "right": manifest["force"]["noise_sd_n"]}
        else:
            sigma = ref["force_noise_sd_n"]
        stats = adapter.force_statistics(key)
        rows["FORCE_STATS_B"] = E2.force_stats_b(stats, ref["force_reference"], force["time_s"], sigma, FORCE_STEP_N)

    # Cable containment per sample (full record), and the pre-release window for the release case
    try:
        intervals = adapter.cable_intervals(key)
        if isinstance(intervals, dict):
            rows["CABLE_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": "typed refusal, no vertical payload"}
        else:
            rows["CABLE_CONTAINMENT_B"] = E2.cable_containment_b(intervals, ref["cable_true_dz_m"])
            if case.get("release_window"):
                window = V.select_prerelease_window(ref["force_true_sample_times_s"], ref["release_time_s"])
                rows["CABLE_CONTAINMENT_B_PRE_RELEASE"] = E2.cable_containment_b(
                    intervals, ref["cable_true_dz_m"], window=window)
                rows["FORCE_STATS_B_PRE_RELEASE"] = {"status": "NOT_EMITTED",
                                                     "reason": "consumer emits full-window statistics only"}
    except E.NotEmitted as exc:
        rows["CABLE_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": str(exc)}

    # Event brackets: compared only if emitted
    rows["EVENT_BRACKET_B"] = E2.event_brackets_b(adapter.event_brackets(key))
    return rows


def run(spec, spec_file_sha256, lake_root, adapter, bsg_root, python, evaluator_commit, environ=None,
        expected_sha256=None):
    """Execute Phase B after the gate. Returns the outcomes document (no protected values inside)."""
    environ = os.environ if environ is None else environ
    gate = E2.protected_gate(spec, spec_file_sha256, environ=environ, expected_sha256=expected_sha256)
    outcomes = {"phase": "B_PROTECTED_CONFORMANCE_V2", "gate": gate, "spec_sha256": spec["spec_sha256"], "cases": {}}
    for case in spec["cases"]:
        key = case["case_key"]
        try:
            loaded = E2.load_protected_reference(lake_root, case["package_id"], kind=case["kind"])
            ref = E2.normalize_writer_document(case["kind"], E2.truth_reference_document(loaded))
        except (E2.ProtectedReferenceRefused, E2.ProtectedReferenceIncomplete) as exc:
            outcomes["cases"][key] = {"status": "BLOCKED_PROTECTED_REFERENCE", "reason": str(exc)}
            continue
        outcomes["cases"][key] = {"catalog_sha256": loaded["catalog_sha256"],
                                  "rows": run_case(case, adapter, lake_root, ref)}
    outcomes_bytes = E.canonical_bytes(outcomes)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "phase-b-v2-outcomes.json").write_bytes(outcomes_bytes)
    return outcomes


def execution_receipts(spec, outcomes, bundle_shas, spec_file_sha256, evaluator_commit, started, finished,
                       outcomes_bytes):
    """Per-case execution receipts: evaluator commit, spec sha, catalog sha, consumer attempt and bundle sha, times, outcomes sha."""
    outcomes_sha = hashlib.sha256(outcomes_bytes).hexdigest()
    out = {}
    for case in spec["cases"]:
        key = case["case_key"]
        entry = outcomes["cases"].get(key, {})
        out[key] = E2.build_execution_receipt(
            case_key=key, attempt_id=case["consumer_attempt_id"], bundle_sha256=bundle_shas.get(key),
            spec_sha256=spec["spec_sha256"], spec_file_sha256=spec_file_sha256,
            catalog_sha256=entry.get("catalog_sha256"), evaluator_commit=evaluator_commit,
            started_utc=started, finished_utc=finished, outcomes_sha256=outcomes_sha)
    return out


def publish_all(spec, outcomes, outcomes_bytes, spec_bytes, spec_file_sha256, bundle_shas, lake_root,
                bsg_root, python):
    """Publish one EvaluationReceipt per case that has a protected reference, then read it back byte for byte."""
    results = {}
    for case in spec["cases"]:
        key = case["case_key"]
        catalog = outcomes["cases"].get(key, {}).get("catalog_sha256")
        if catalog is None:
            results[key] = {"status": "NOT_PUBLISHED", "reason": outcomes["cases"][key]["status"]}
            continue
        execution_id = f"res908v2-{key}-{spec_file_sha256[:12]}".lower()
        receipt = E2.build_evaluation_receipt(
            execution_id=execution_id, spec_file_sha256=spec_file_sha256,
            result_bundle_sha256=bundle_shas[key], catalog_sha256=catalog,
            outcomes_bytes=outcomes_bytes, disposition="PROTECTED_PHASE_COMPLETED")
        receipt_bytes = E.canonical_bytes(receipt)
        receipt_path = RESULTS / "receipts" / f"{execution_id}.json"
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_bytes(receipt_bytes)
        spec_path = HERE / "spec-v2.json"
        outcomes_path = RESULTS / "phase-b-v2-outcomes.json"
        E2.publish_evaluation_cli(lake_root, bundle_attempt_id(case), receipt_path, spec_path,
                                  outcomes_path, bsg_root, python)
        results[key] = E2.readback_evaluation(lake_root, execution_id, receipt_bytes, spec_bytes, outcomes_bytes)
    return results


def bundle_attempt_id(case):
    return case["consumer_attempt_id"]


if __name__ == "__main__":
    raise SystemExit("Phase B is run only after the lead freezes spec-v2; see the module docstring.")
