"""RES-908 v2 Phase B (protected reference conformance, class B). NOT EXECUTED in prep.

Order of operations (any refusal stops before a protected file is opened):
  1. protected_gate: RES908_PROTECTED_PHASE=1, expected rules digest, and RES908_V2_FROZEN_BY_LEAD == spec_rules_sha256
  2. load_pins: cohort-pins-v2.json bound to the rules, its sha file, and the committed publication log
  3. producer_binding_check: imported producer files and numpy/scipy versions
  4. Phase A admission against the published bundles (get-result): pins, supersession, isolation.json, identities
  5. per case: load_protected_reference (binding checks), normalize, protected comparisons, case verdict
  6. outcomes and receipts go ONLY to the git-ignored protected-run directory; publish-evaluation to the lake;
     the committed summary holds verdicts, counts and identities, never reference values.
"""

import hashlib
import json
import subprocess
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import model_reference as MR
from . import references_v2 as V
from . import truth_normalizer as TN

HERE = Path(__file__).resolve().parent
PROTECTED_RUN = HERE / "protected-run"
SUMMARY_PATH = HERE / "results-v2" / "phase-b-summary-v2.json"
REPO_ROOT = HERE.parents[1]


def _lpt_window(lpt_times_src, lo, hi):
    return [t for t in lpt_times_src if float(lo) <= t <= float(hi)]


def _expected_binding(case):
    return {"case_id": case["case_id"], "acquisition_id": case["public_binding"]["acquisition_id"],
            "source_manifest_sha256": case["source_manifest"]["sha256"],
            "generation_receipt_sha256": case["public_binding"]["generation_receipt_sha256"],
            "producer_revision": case["producer_revision"]}


def run_case_b(case, adapter, lake_root, ref, manifest):
    """Protected comparisons for one case. Every result is a typed row. Values appear only in the protected outcome."""
    key = case["case_key"]
    rows = {}
    streams = E2.source_streams(lake_root, case)
    labels = ref["comparability"]
    lpt_src = streams["lpt"]["sample_index"]
    lpt_times_src = streams["lpt"]["time_s"]
    release = ref.get("release_time_s")

    # Acquired-zero identity: the first SOURCE row must be the declared zero (public), and the protected
    # displacements are re-zeroed at that row.
    zero_row = lpt_src[0]
    declared_zero = TN.acquired_zero_index(case["kind"], manifest)
    zero_ok = zero_row == declared_zero
    rezero = ref["cable_dz_true_m"][zero_row] if ref["cable_dz_true_m"] else None

    # CLOCK_CONTAINMENT_B
    try:
        comp = adapter.clock_components(key)
        if labels["CLOCK_CONTAINMENT_B"] != TN.COMPARABLE:
            rows["CLOCK_CONTAINMENT_B"] = {"status": labels["CLOCK_CONTAINMENT_B"]}
        else:
            window = _lpt_window(lpt_times_src, comp["window"][0], comp["window"][1])
            rows["CLOCK_CONTAINMENT_B"] = E2.clock_containment_b(
                {"nominal_alpha": comp["nominal_alpha"], "nominal_beta": comp["nominal_beta"]},
                comp["max_bound_s"], window, ref["clocks"])
    except E.NotEmitted as exc:
        if case["kind"] == "PLANAR_CONSTRAINED_GUIDE_JITTER":
            rows["CLOCK_CONTAINMENT_B"] = {"status": "NOT_APPLICABLE",
                                           "reason": "no coupled map by design (unbounded jitter refusal)"}
        else:
            rows["CLOCK_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": str(exc)}

    # FORCE_STATS_B_MODEL (spatial only; planar is MODEL_DOMAIN_MISMATCH_NOT_COMPARED)
    if labels["FORCE_STATS_B_MODEL"] != TN.COMPARABLE:
        rows["FORCE_STATS_B_MODEL"] = {"status": labels["FORCE_STATS_B_MODEL"], "reason": ref["force_model"]["reason"]}
    else:
        force = streams["force"]
        adc_step, saturation = TN.adc_declaration(case["kind"], manifest)
        if saturation:
            rows["FORCE_STATS_B_MODEL"] = {"status": "NOT_EMITTED", "reason": "SATURATION_PRESENT in the public declaration"}
        else:
            instants = [ref["force_true_times_s"][s] for s in force["sample_index"]]
            model = MR.noiseless_force_model(ref["latent"]["edges_s"], ref["latent"]["loads_n"], instants)
            sigma = float(manifest["force"]["noise_sd_n"])
            block = E2.force_stats_b(adapter.force_statistics(key), model, force["time_s"],
                                     {"left": sigma, "right": sigma}, adc_step)
            latent = MR.latent_piecewise(ref["latent"]["edges_s"], ref["latent"]["loads_n"], instants)
            rows["FORCE_STATS_B_MODEL"] = {"model": MR.NAME, "result": block,
                                           "informational": MR.informational_discrepancy(model, latent, force["time_s"])}

    # Cable containment (full record), re-zeroed at the acquired zero identity.
    if labels["CABLE_CONTAINMENT_B"] != TN.COMPARABLE:
        rows["CABLE_CONTAINMENT_B"] = {"status": labels["CABLE_CONTAINMENT_B"]}
    elif not zero_ok:
        rows["CABLE_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": "acquired zero identity differs from the public declaration"}
    else:
        try:
            intervals = adapter.cable_intervals(key)
            if isinstance(intervals, dict):
                rows["CABLE_CONTAINMENT_B"] = {"status": "NOT_APPLICABLE", "reason": "typed refusal, no vertical payload"}
            else:
                truth = [ref["cable_dz_true_m"][s] - rezero for s in lpt_src]
                rows["CABLE_CONTAINMENT_B"] = E2.cable_containment_b(intervals, truth)
                if release is not None:
                    times = [ref["lpt_true_times_s"][s] for s in lpt_src]
                    positions = V.select_prerelease_window(times, release)
                    rows["CABLE_CONTAINMENT_B_PRE_RELEASE"] = E2.cable_containment_b(intervals, truth, window=positions)
                    rows["CABLE_CONTAINMENT_B"]["status"] = "NOT_APPLICABLE"
                    rows["CABLE_CONTAINMENT_B"]["reason"] = "release verdict uses CABLE_CONTAINMENT_B_PRE_RELEASE"
        except E.NotEmitted as exc:
            rows["CABLE_CONTAINMENT_B"] = {"status": "NOT_EMITTED", "reason": str(exc)}

    if release is not None:
        force_positions = V.select_prerelease_window(
            [ref["force_true_times_s"][s] for s in streams["force"]["sample_index"]], release)
        rows["FORCE_STATS_B_PRE_RELEASE"] = {"status": "NOT_EMITTED", "reason": "consumer emits full-window statistics only",
                                             "window_samples": len(force_positions)}

    if labels["EVENT_BRACKET_B"] != TN.COMPARABLE:
        rows["EVENT_BRACKET_B"] = {"status": labels["EVENT_BRACKET_B"]}
    else:
        rows["EVENT_BRACKET_B"] = E2.event_brackets_b(adapter.event_brackets(key))
    return rows


def named_statuses(a_rows, b_rows):
    """(name, status) for the verdict. A rows are flattened as in evaluate_v2; B rows per channel and metric."""
    named = E2.flatten_statuses(a_rows)
    for name, value in b_rows.items():
        if isinstance(value, dict) and "result" in value:
            for ch, metrics in value["result"].items():
                for m, d in metrics.items():
                    named.append((f"{name}.{ch}.{m}", d["status"]))
        elif isinstance(value, dict) and "status" in value:
            named.append((name, value["status"]))
    return named


def _git_head():
    return subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


RUN1_SPEC_PREFIX = "2b88c2b6ccd9"  # spec file digest prefix used in run 1 (execution ids res908v2-<case>-<prefix>)
R2_OUTCOMES_DIR = PROTECTED_RUN / "r2-outcomes"
R2_COMBINED_NAME = "phase-b-outcomes-v2-r2.json"
R2_PUBLICATION_NAME = "publication-r2.json"
SLACK_CASE_KEY = "slack_bce24d2c"


def run1_execution_id(case_key):
    return f"res908v2-{case_key}-{RUN1_SPEC_PREFIX}"


def slack_annotation(spec, a_rows, slack_count):
    """Annotation only. The FAIL of SLACK_EVIDENCE_A is not changed (lead decision: no rule amendment after protected access)."""
    named = dict(E2.flatten_statuses(a_rows))
    passing = []
    if named.get("CABLE_NO_VERTICAL_ON_REFUSAL_A") == "PASS":
        passing.append("no vertical payload emitted (CABLE_NO_VERTICAL_ON_REFUSAL_A PASS)")
    if named.get("REFUSAL_TABLE_B") == "PASS":
        passing.append("product refusal CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED emitted; refusal set equal to the expectation (REFUSAL_TABLE_B PASS)")
    passing.append(f"observed slack=1 samples in SOURCE angle.csv: {slack_count}")
    passing.append("producer-to-product correspondence recorded (refusal_table.slack_correspondence)")
    return {
        "code": "RULE_DEFECT_PENDING_OWNER_ADJUDICATION",
        "failing_row": "SLACK_EVIDENCE_A",
        "clauses": {
            "cable.slack_refusal": spec["cable"]["slack_refusal"],
            "refusal_table.slack_correspondence": E.canonical_bytes(spec["refusal_table"]["slack_correspondence"]).decode("ascii").rstrip("\n"),
        },
        "passing_scientific_checks": passing,
        "verdict_computation": "unchanged: the frozen FAIL stands",
    }


def run(lake_root=E2.LAKE_ROOT_DEFAULT, bsg_root=REPO_ROOT, python="E:/Data/Projects/BioSynGenBenchmark/.venv/Scripts/python.exe",
        environ=None, expected_rules_sha256=None, publish=False):
    """Phase B (run 2). One outcome file per case; each execution id binds that case's outcome digest.
    Protected-derived outcomes go only to the git-ignored protected-run directory and the lake."""
    import os
    environ = os.environ if environ is None else environ
    spec, file_sha = E2.load_spec_v2()
    gate = E2.protected_gate(spec, file_sha, environ=environ, expected_sha256=expected_rules_sha256)
    pins = E2.load_pins(spec)
    view = E2.materialize(spec, pins)
    spatial = next(c for c in spec["cases"] if c["kind"].startswith("SPATIAL"))
    spatial_manifest = Path(lake_root, "source/objects/sha256", spatial["source_manifest"]["sha256"][:2],
                            spatial["source_manifest"]["sha256"]).read_bytes()
    binding = E2.producer_binding_check(spatial_manifest)
    if binding["status"] != "BOUND":
        raise E2.AdmissionRefused(f"producer binding refused: {binding['reason']}")

    adapter = E2.ConsumerAdapterV2({c["case_key"]: c["consumer_attempt_id"] for c in view["cases"]},
                                   {c["case_key"]: _count_rows(lake_root, c) for c in view["cases"]})
    a_result = E2.run_observation_domain_v2(view, lake_root, adapter)
    if a_result["admission"]["status"] != "ADMITTED":
        raise E2.AdmissionRefused("; ".join(a_result["admission"]["reasons"]))

    pins_sha = hashlib.sha256(E2.PINS_PATH.read_bytes()).hexdigest()
    cases_out = {}
    for case in view["cases"]:
        key = case["case_key"]
        source_manifest = Path(lake_root, "source/objects/sha256", case["source_manifest"]["sha256"][:2],
                               case["source_manifest"]["sha256"]).read_bytes()
        base = {"kind": "RES908_CASE_OUTCOME", "run": "r2", "case_key": key, "rules_sha256": spec["spec_rules_sha256"],
                "pins_sha256": pins_sha, "supersedes_execution_id": run1_execution_id(key),
                "admission": a_result["admission"]["status"], "producer_binding": binding["status"],
                "a_rows": a_result["cases"].get(key, [])}
        try:
            loaded = E2.load_protected_reference(lake_root, case["package_id"], case["kind"], _expected_binding(case))
            ref = E2.normalize_writer_document(case["kind"], loaded, source_manifest, case["case_id"])
        except (E2.ProtectedReferenceRefused, E2.ProtectedReferenceIncomplete) as exc:
            base.update({"status": "BLOCKED_PROTECTED_REFERENCE", "reason": str(exc), "verdict": {
                "verdict": "INCOMPLETE", "applicable_rows": 0, "not_pass": [], "limitations": []},
                "verdict_name": "PROTECTED_CASE_INCOMPLETE"})
            cases_out[key] = base
            continue
        manifest = json.loads(source_manifest.decode("utf-8"))
        b_rows = run_case_b(case, adapter, lake_root, ref, manifest)
        verdict = E2.case_verdict(named_statuses(a_result["cases"][key], b_rows))
        base.update({"catalog_sha256": loaded["catalog_sha256"], "b_rows": b_rows, "verdict": verdict,
                     "verdict_name": "PROTECTED_CASE_" + verdict["verdict"]})
        if key == SLACK_CASE_KEY:
            streams = E2.source_streams(lake_root, case)
            base["annotation"] = slack_annotation(spec, a_result["cases"][key], sum(streams["angle"]["slack"]))
        cases_out[key] = base

    R2_OUTCOMES_DIR.mkdir(parents=True, exist_ok=True)
    per_case = {}
    for key, outcome in cases_out.items():
        data = E.canonical_bytes(outcome)
        sha = hashlib.sha256(data).hexdigest()
        path = R2_OUTCOMES_DIR / f"{key}.json"
        path.write_bytes(data)
        per_case[key] = {"outcome_sha256": sha, "outcome_path": str(path),
                         "execution_id": f"res908v2-{key}-{file_sha[:12]}-r2-{sha[:12]}"}
    combined = {"phase": "B_PROTECTED_CONFORMANCE_V2_R2", "rules_sha256": spec["spec_rules_sha256"], "pins_sha256": pins_sha,
                "spec_file_sha256": file_sha, "gate": gate, "producer_binding": binding,
                "admission": a_result["admission"], "cases": cases_out, "per_case": per_case}
    (PROTECTED_RUN / R2_COMBINED_NAME).write_bytes(E.canonical_bytes(combined))
    publication = None
    if publish:
        publication = publish_r2(spec, pins, cases_out, per_case, lake_root, bsg_root, python, file_sha)
        (PROTECTED_RUN / R2_PUBLICATION_NAME).write_bytes(E.canonical_bytes(publication))
    return {"combined": combined, "publication": publication}


def _count_rows(lake_root, case):
    return len(E.load_source_csv(lake_root, case["source_streams"]["force"])["time_s"])


def publish_r2(spec, pins, cases_out, per_case, lake_root, bsg_root, python, spec_file_sha256):
    """One EvaluationReceipt per case with a protected reference. Each receipt binds its own outcome file.
    Readback compares the stored receipt, specification and that case's outcome bytes."""
    spec_bytes = Path(E2.SPEC_V2_PATH).read_bytes()
    attempts = {p["case_key"]: p["consumer_attempt_id"] for p in pins["cases"]}
    results = {}
    for case in spec["cases"]:
        key = case["case_key"]
        outcome = cases_out.get(key, {})
        if "catalog_sha256" not in outcome:
            results[key] = {"status": "NOT_PUBLISHED", "reason": outcome.get("status")}
            continue
        outcome_path = Path(per_case[key]["outcome_path"])
        outcome_bytes = outcome_path.read_bytes()
        execution_id = per_case[key]["execution_id"]
        receipt = E2.build_evaluation_receipt(
            execution_id=execution_id, spec_file_sha256=spec_file_sha256,
            result_bundle_sha256=E2.result_publication_manifest(lake_root, attempts[key]),
            catalog_sha256=outcome["catalog_sha256"], outcomes_bytes=outcome_bytes,
            disposition=outcome["verdict_name"])
        receipt_bytes = E.canonical_bytes(receipt)
        receipt_path = PROTECTED_RUN / "r2-receipts" / f"{execution_id}.json"
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_bytes(receipt_bytes)
        E2.publish_evaluation_cli(lake_root, attempts[key], receipt_path, E2.SPEC_V2_PATH, outcome_path, bsg_root, python)
        readback = E2.readback_evaluation(lake_root, execution_id, receipt_bytes, spec_bytes, outcome_bytes)
        results[key] = {"execution_id": execution_id, "receipt_sha256": readback["manifest_sha256"],
                        "outcome_sha256": per_case[key]["outcome_sha256"], "readback": readback["status"],
                        "readback_checks": readback["checks"], "verdict": outcome["verdict_name"],
                        "attempt_id": attempts[key]}
    return results


def public_summary(spec, pins, outcomes):
    """Committed summary: verdicts, counts, row names and statuses, limitations, and non-protected identities.
    It contains no reference statistics, margins, discrepancies, or arrays, and no float values."""
    by_key = {c["case_key"]: c for c in pins["cases"]}
    cases = {}
    counts = {}
    for key, item in outcomes["cases"].items():
        verdict = item.get("verdict", {"verdict": "INCOMPLETE", "applicable_rows": 0, "not_pass": [], "limitations": []})
        counts[verdict["verdict"]] = counts.get(verdict["verdict"], 0) + 1
        cases[key] = {"package_id": by_key[key]["package_id"], "consumer_attempt_id": by_key[key]["consumer_attempt_id"],
                      "catalog_sha256": item.get("catalog_sha256"), "status": item.get("status", "EVALUATED"),
                      "verdict": verdict["verdict"], "applicable_rows": verdict["applicable_rows"],
                      "not_pass": verdict["not_pass"], "limitations": verdict["limitations"],
                      "reason": item.get("reason")}
    return {"phase": "B_SUMMARY_V2", "rules_sha256": spec["spec_rules_sha256"], "pins_sha256": outcomes["pins_sha256"],
            "gate": "PASSED", "admission": outcomes["admission"]["status"], "producer_binding": outcomes["producer_binding"]["status"],
            "counts": counts, "tolerances": sorted(spec["tolerances"]), "cases": cases}


if __name__ == "__main__":
    raise SystemExit("Phase B is run only after the lead freezes the rules digest and the pins are published.")
