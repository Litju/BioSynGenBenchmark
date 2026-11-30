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


def run(lake_root=E2.LAKE_ROOT_DEFAULT, bsg_root=REPO_ROOT, python="E:/Data/Projects/BioSynGenBenchmark/.venv/Scripts/python.exe",
        environ=None, expected_rules_sha256=None, publish=False):
    """Execute Phase B after every gate. Writes protected outputs to PROTECTED_RUN only, the verdict summary to
    SUMMARY_PATH, and publishes to the lake only when publish=True."""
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

    outcomes = {"phase": "B_PROTECTED_CONFORMANCE_V2", "rules_sha256": spec["spec_rules_sha256"],
                "pins_sha256": hashlib.sha256(E2.PINS_PATH.read_bytes()).hexdigest(), "gate": gate,
                "producer_binding": binding, "admission": a_result["admission"], "cases": {}}
    for case in view["cases"]:
        key = case["case_key"]
        source_manifest = Path(lake_root, "source/objects/sha256", case["source_manifest"]["sha256"][:2],
                               case["source_manifest"]["sha256"]).read_bytes()
        try:
            loaded = E2.load_protected_reference(lake_root, case["package_id"], case["kind"], _expected_binding(case))
            ref = E2.normalize_writer_document(case["kind"], loaded, source_manifest, case["case_id"])
        except (E2.ProtectedReferenceRefused, E2.ProtectedReferenceIncomplete) as exc:
            outcomes["cases"][key] = {"status": "BLOCKED_PROTECTED_REFERENCE", "reason": str(exc),
                                      "verdict": "PROTECTED_CASE_INCOMPLETE"}
            continue
        manifest = json.loads(source_manifest.decode("utf-8"))
        b_rows = run_case_b(case, adapter, lake_root, ref, manifest)
        named = named_statuses(a_result["cases"][key], b_rows)
        verdict = E2.case_verdict(named)
        outcomes["cases"][key] = {"catalog_sha256": loaded["catalog_sha256"], "a_rows": a_result["cases"][key],
                                  "b_rows": b_rows, "verdict": verdict,
                                  "verdict_name": "PROTECTED_CASE_" + verdict["verdict"]}
    PROTECTED_RUN.mkdir(exist_ok=True)
    outcomes_bytes = E.canonical_bytes(outcomes)
    (PROTECTED_RUN / "phase-b-outcomes-v2.json").write_bytes(outcomes_bytes)
    publication = None
    if publish:
        publication = publish_all(spec, pins, outcomes, outcomes_bytes, file_sha, lake_root, bsg_root, python)
    summary = public_summary(spec, pins, outcomes)
    summary["publication"] = publication
    SUMMARY_PATH.parent.mkdir(exist_ok=True)
    SUMMARY_PATH.write_bytes(E.canonical_bytes(summary))
    return summary


def _count_rows(lake_root, case):
    return len(E.load_source_csv(lake_root, case["source_streams"]["force"])["time_s"])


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


def publish_all(spec, pins, outcomes, outcomes_bytes, spec_file_sha256, lake_root, bsg_root, python):
    """One EvaluationReceipt per case that has a protected reference; disposition is the case verdict; read back."""
    spec_bytes = Path(E2.SPEC_V2_PATH).read_bytes()
    results = {}
    for case in spec["cases"]:
        key = case["case_key"]
        item = outcomes["cases"].get(key, {})
        if "catalog_sha256" not in item:
            results[key] = {"status": "NOT_PUBLISHED", "reason": item.get("status")}
            continue
        attempt = next(p["consumer_attempt_id"] for p in pins["cases"] if p["case_key"] == key)
        execution_id = f"res908v2-{key}-{spec_file_sha256[:12]}".lower()
        receipt = E2.build_evaluation_receipt(
            execution_id=execution_id, spec_file_sha256=spec_file_sha256,
            result_bundle_sha256=E2.result_publication_manifest(lake_root, attempt),
            catalog_sha256=item["catalog_sha256"], outcomes_bytes=outcomes_bytes,
            disposition=item["verdict_name"])
        receipt_bytes = E.canonical_bytes(receipt)
        receipt_path = PROTECTED_RUN / "receipts" / f"{execution_id}.json"
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_bytes(receipt_bytes)
        outcomes_path = PROTECTED_RUN / "phase-b-outcomes-v2.json"
        E2.publish_evaluation_cli(lake_root, attempt, receipt_path, E2.SPEC_V2_PATH, outcomes_path, bsg_root, python)
        results[key] = E2.readback_evaluation(lake_root, execution_id, receipt_bytes, spec_bytes, outcomes_bytes)
    return results


if __name__ == "__main__":
    raise SystemExit("Phase B is run only after the lead freezes the rules digest and the pins are published.")
