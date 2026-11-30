"""Write results-v2/evaluation-supersession-v2.json: run-1 evaluations superseded by the r2 evaluations.

Run-1 receipts are read back from the lake (publication receipt, then the stored receipt bytes, digest-checked), and
their outcomes digest is compared with the local run-1 outcome file. The r2 entries come from publication-r2.json,
which the r2 run wrote after its own readback. Nothing protected-derived is committed.
"""

import hashlib
import json
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import run_phase_b_v2 as PB

HERE = Path(__file__).resolve().parent
OUT = HERE / "results-v2" / "evaluation-supersession-v2.json"
REASON = ("run-1 lacked implementation of frozen rules (observation identity item, sample identity via identity records, "
          "guide attachment row); outcomes superseded; bytes retained")


def build(lake_root=E2.LAKE_ROOT_DEFAULT):
    spec, file_sha = E2.load_spec_v2()
    run1_outcome_bytes = (PB.PROTECTED_RUN / "phase-b-outcomes-v2-run1.json").read_bytes()
    run1_outcome_sha = hashlib.sha256(run1_outcome_bytes).hexdigest()
    publication = json.loads((PB.PROTECTED_RUN / PB.R2_PUBLICATION_NAME).read_text(encoding="utf-8"))
    entries = []
    for case in spec["cases"]:
        key = case["case_key"]
        run1_id = PB.run1_execution_id(key)
        pub_path = Path(lake_root) / "evaluations/protected" / f"{run1_id}.json"
        pub = json.loads(pub_path.read_bytes().decode("utf-8"))
        receipt_bytes = E2._read_stored(lake_root, pub["manifest"])
        if hashlib.sha256(receipt_bytes).hexdigest() != pub["manifest"]:
            raise RuntimeError(f"run-1 receipt digest mismatch for {run1_id}")
        receipt = json.loads(receipt_bytes.decode("utf-8"))
        if receipt["outcomes"] != run1_outcome_sha:
            raise RuntimeError(f"run-1 outcomes digest does not match the local run-1 outcome file for {run1_id}")
        r2 = publication[key]
        entries.append({
            "case_key": key,
            "run1_execution_id": run1_id,
            "run1_receipt_sha256": pub["manifest"],
            "run1_outcomes_sha256": run1_outcome_sha,
            "run1_disposition": receipt["disposition"],
            "r2_execution_id": r2["execution_id"],
            "r2_receipt_sha256": r2["receipt_sha256"],
            "r2_outcomes_sha256": r2["outcome_sha256"],
            "reason": REASON,
            "evaluator_default": "EXCLUDE",
            "original_bytes_retained": True,
        })
    doc = {"schema": "RES908-EVALUATION-SUPERSESSION-1.0", "issue": "RES-908", "append_only": True,
           "rules_sha256": spec["spec_rules_sha256"], "spec_file_sha256": file_sha,
           "run1_run": "superseded; run-1 outcome file and receipts retained in the lake evaluations/protected zone",
           "r2_run": "current; r2 outcome files reference the superseded run-1 id in supersedes_execution_id",
           "entries": entries}
    OUT.write_bytes(E.canonical_bytes(doc))
    return doc


if __name__ == "__main__":
    build()
