"""RES-908 post-evaluation slack correction. Historical runners replay the frozen rules."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import run_phase_b_v2 as PB
from .references_v2 import SLACK_CODE_CORRESPONDENCE

CORRECTION_PATH = PB.HERE / "slack-correction-v1.json"


def producer_slack_row(case, lake_root):
    code = SLACK_CODE_CORRESPONDENCE["producer_code"]
    try:
        diagnostic = json.loads(E.load_source_bytes(lake_root, case["slack_refusal_evidence"]))
    except (E.SpecIntegrityError, ValueError) as exc:
        return E2._row("SLACK_EVIDENCE_A", "FAIL", reason=str(exc))
    ok = (isinstance(diagnostic, dict) and diagnostic.get("refusal") == code
          and diagnostic.get("source_manifest_sha256") == case["source_manifest"]["sha256"])
    return E2._row("SLACK_EVIDENCE_A", "PASS" if ok else "FAIL", digest_verified=True,
                   producer_code=code, producer_refusal_and_source_binding_match=ok)


def run(lake_root, expected_rules_sha256, publish):
    spec, file_sha = E2.load_spec_v2()
    E2.protected_gate(spec, file_sha, expected_sha256=expected_rules_sha256)
    correction_bytes = CORRECTION_PATH.read_bytes()
    correction = json.loads(correction_bytes)
    correction_sha = hashlib.sha256(correction_bytes).hexdigest()
    pins = E2.load_pins(spec)
    pins_sha = hashlib.sha256(E2.PINS_PATH.read_bytes()).hexdigest()
    if (file_sha != correction["frozen_spec_file_sha256"]
            or spec["spec_rules_sha256"] != correction["frozen_rules_sha256"]
            or pins_sha != correction["cohort_pins_sha256"]
            or any(correction[key] != SLACK_CODE_CORRESPONDENCE[key] for key in ("producer_code", "product_code"))):
        raise E.SpecIntegrityError("correction binding mismatch")
    view = E2.materialize(spec, pins)
    key = correction["case_key"]
    case = next(c for c in view["cases"] if c["case_key"] == key)
    attempts = {c["case_key"]: c["consumer_attempt_id"] for c in view["cases"]}
    adapter = E2.ConsumerAdapterV2(attempts, {key: PB._count_rows(lake_root, case)})
    problems = E2.pin_problems(view)
    if problems:
        raise E2.AdmissionRefused(str(problems))
    admission = E2.admit_cohort(view, {k: adapter.admission_record(k) for k in attempts},
                                E2.load_supersession(lake_root))
    if admission["status"] != "ADMITTED":
        raise E2.AdmissionRefused(str(admission["reasons"]))

    historical_id = correction["supersedes_execution_id"]
    historical_pub = json.loads(E2._guarded_read(Path(lake_root, "evaluations/protected", historical_id + ".json")))
    sha = correction["historical_receipt_sha256"]
    if historical_pub.get("manifest") != sha or historical_pub.get("publication_id") != historical_id:
        raise E.SpecIntegrityError("historical publication binding mismatch")
    historical = json.loads(E2._read_verified(E2._object_path(lake_root, "protected", sha), sha, None, "historical receipt"))
    bundle_sha = E2.result_publication_manifest(lake_root, attempts[key])
    if (historical["result_bundle"] != bundle_sha or historical["specification"] != file_sha
            or historical["disposition"] != "PROTECTED_CASE_FAIL"):
        raise E.SpecIntegrityError("historical evaluation binding mismatch")

    a_rows = E2.case_a_rows(case, lake_root, adapter)
    corrected = producer_slack_row(case, lake_root)
    matches = [index for index, row in enumerate(a_rows) if row.get("quantity") == correction["row"]]
    if len(matches) != 1:
        raise E.SpecIntegrityError("expected one historical slack evidence row")
    a_rows[matches[0]] = corrected
    spatial = next(c for c in view["cases"] if c["kind"].startswith("SPATIAL"))
    binding = E2.producer_binding_check(E.load_source_bytes(lake_root, spatial["source_manifest"]))
    if binding["status"] != "BOUND":
        raise E2.AdmissionRefused(binding["reason"])
    loaded = E2.load_protected_reference(lake_root, case["package_id"], case["kind"], PB._expected_binding(case))
    if loaded["catalog_sha256"] != historical["protected_reference"]:
        raise E.SpecIntegrityError("protected catalog changed since the historical evaluation")
    manifest_bytes = E.load_source_bytes(lake_root, case["source_manifest"])
    ref = E2.normalize_writer_document(case["kind"], loaded, manifest_bytes, case["case_id"])
    b_rows = PB.run_case_b(case, adapter, lake_root, ref, json.loads(manifest_bytes))
    verdict = E2.case_verdict(PB.named_statuses(a_rows, b_rows))
    disposition = "PROTECTED_CASE_" + verdict["verdict"]
    outcome = {"kind": "RES908PostEvaluationOutcome", "case_key": key, "correction_sha256": correction_sha,
               "evaluator_commit": PB._git_head(), "supersedes_execution_id": historical_id,
               "a_rows": a_rows, "b_rows": b_rows, "verdict": verdict}
    data = E.canonical_bytes(outcome)
    outcome_sha = hashlib.sha256(data).hexdigest()
    execution = f"res908-{key}-posteval-{outcome_sha[:12]}"
    receipt = E2.build_evaluation_receipt(execution_id=execution, spec_file_sha256=correction_sha,
                                         result_bundle_sha256=bundle_sha, catalog_sha256=loaded["catalog_sha256"],
                                         outcomes_bytes=data, disposition=disposition)
    receipt_bytes = E.canonical_bytes(receipt)
    work = PB.PROTECTED_RUN / execution
    work.mkdir(parents=True, exist_ok=True)
    receipt_path, outcome_path = work / "receipt.json", work / "outcome.json"
    receipt_path.write_bytes(receipt_bytes)
    outcome_path.write_bytes(data)
    readback = None
    if publish:
        publication = Path(lake_root, "evaluations/protected", execution + ".json")
        if not publication.exists():
            E2.publish_evaluation_cli(lake_root, attempts[key], receipt_path, CORRECTION_PATH, outcome_path,
                                      PB.REPO_ROOT, sys.executable)
        readback = E2.readback_evaluation(lake_root, execution, receipt_bytes, correction_bytes, data)
    return {"execution_id": execution, "attempt_id": attempts[key], "evaluator_commit": outcome["evaluator_commit"],
            "specification_sha256": correction_sha, "historical_receipt_sha256": sha,
            "historical_execution_id": historical_id, "historical_disposition": historical["disposition"],
            "outcome_sha256": outcome_sha, "protected_catalog_sha256": loaded["catalog_sha256"],
            "disposition": disposition, "row_statuses": dict(PB.named_statuses(a_rows, b_rows)), "readback": readback}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-root", default=E2.LAKE_ROOT_DEFAULT)
    parser.add_argument("--expected-rules-sha256", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.lake_root, args.expected_rules_sha256, args.publish), indent=2))
