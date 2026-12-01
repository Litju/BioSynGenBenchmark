"""Write the amendment-3 evaluation supersession and the terminal eight-package disposition matrix.

Reads only public lake receipts and the committed summaries (no protected values). Run after run_amendment_v3.
"""

import json
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2

HERE = Path(__file__).resolve().parent
OUT = HERE / "results-v3"
V2 = json.loads((HERE / "results-v2/phase-b-v2-verdicts.json").read_bytes())
V3 = json.loads((OUT / "amendment-v3-summary.json").read_bytes())
PREVIOUS = {"guide_827b4359": "res908v2-guide_827b4359-2b88c2b6ccd9-r2-cd4b62a482e8",
            "jitter_9f0b6d0a": "res908v2-jitter_9f0b6d0a-2b88c2b6ccd9-r2-95b82487340f",
            "taut_bd2bd8c0": "res908v2-taut_bd2bd8c0-2b88c2b6ccd9-r2-7705d350c730",
            "slack_bce24d2c": "res908-slack_bce24d2c-posteval-bd0738cb491f",
            "release_02b17a33": "res908v2-release_02b17a33-2b88c2b6ccd9-r2-493c748a6185"}
# First amendment-3 publication: its driver removed carried v2 rows the frozen amendment does not replace
# (release lost nine FORCE_STATS_B_MODEL rows). Superseded as an implementation defect; bytes retained.
V3_RUN1 = {"guide_827b4359": "res908v3-guide_827b4359-c5b177d5351f-ac502a85c961",
           "jitter_9f0b6d0a": "res908v3-jitter_9f0b6d0a-c5b177d5351f-ea3878aab998",
           "taut_bd2bd8c0": "res908v3-taut_bd2bd8c0-c5b177d5351f-2f4b632e1e74",
           "slack_bce24d2c": "res908v3-slack_bce24d2c-c5b177d5351f-9f59c7eaac20",
           "release_02b17a33": "res908v3-release_02b17a33-c5b177d5351f-211d8b0fdd47"}
DISPOSITION = {
    "guide_827b4359": "VERIFIED_POSITIVE_COMPARISON: clock, FORCE observation and planar instrument model, guide "
                      "displacement, guided event brackets (onset, reversal, termination contained); mechanics, COM, "
                      "power, RFD and impact refused as expected",
    "jitter_9f0b6d0a": "VERIFIED_POSITIVE_COMPARISON in sample-identity coordinates (FORCE, planar model, guided event "
                       "brackets) plus VERIFIED_EXPECTED_REFUSAL of deterministic coupled timing; nominal labels carry "
                       "no physical-time accuracy (ADJUDICATED_OBSERVABILITY_LIMITATION)",
    "slack_bce24d2c": "VERIFIED_EXPECTED_REFUSAL of whole-record vertical reconstruction (corrected slack evidence) plus "
                      "VERIFIED_POSITIVE_COMPARISON of clock and FORCE incl. the planar instrument model",
    "taut_bd2bd8c0": "VERIFIED_POSITIVE_COMPARISON: clock, cable interval containment, FORCE and planar instrument "
                     "model; COM, 3D trajectory and power refused as expected",
    "spatial_ea5349b7": "VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged)",
    "spatial_bff17ec3": "VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged)",
    "spatial_19759f46": "VERIFIED_POSITIVE_COMPARISON (v2 run 2, unchanged)",
    "release_02b17a33": "VERIFIED_POSITIVE_COMPARISON of pre-release observation-domain FORCE (evaluator-selected "
                        "retrospective window, product kernel) and pre-release cable containment; post-release "
                        "mechanics unsupported (producer NUMERICAL_NOT_QUALIFIED); no autonomous release detection "
                        "claimed (ADJUDICATED_OBSERVABILITY_LIMITATION: grasp-contact loss is not observable from "
                        "FORCE/LPT)",
}


def _receipt_sha(lake_root, execution_id):
    pub = json.loads(E2._guarded_read(Path(lake_root, "evaluations/protected", execution_id + ".json")))
    return pub["manifest"]


def build(lake_root=E2.LAKE_ROOT_DEFAULT):
    entries = []
    for key, previous in PREVIOUS.items():
        current = V3["cases"][key]["evaluation"]
        entries.append({"case_key": key, "superseded_execution_id": V3_RUN1[key],
                        "superseded_receipt_sha256": _receipt_sha(lake_root, V3_RUN1[key]),
                        "reason_code": "AMENDMENT_DRIVER_DEFECT_CARRIED_ROWS_DROPPED",
                        "current_execution_id": current["execution_id"],
                        "current_receipt_sha256": _receipt_sha(lake_root, current["execution_id"]),
                        "current_disposition": current["verdict"], "original_bytes_retained": True,
                        "evaluator_default": "EXCLUDE_HISTORICAL"})
        entries.append({"case_key": key, "superseded_execution_id": previous, "reason_code": "AMENDMENT_3",
                        "superseded_receipt_sha256": _receipt_sha(lake_root, previous),
                        "current_execution_id": current["execution_id"],
                        "current_receipt_sha256": _receipt_sha(lake_root, current["execution_id"]),
                        "current_disposition": current["verdict"], "original_bytes_retained": True,
                        "evaluator_default": "EXCLUDE_HISTORICAL"})
    supersession = {"schema": "RES908-EVALUATION-SUPERSESSION-1.0", "record_id": "res908-evaluation-supersession-v3",
                    "issue": "RES-908", "append_only": True,
                    "reason": "Additive amendment 3 (rules e3184aba) evaluated the newly admitted guided-event and "
                              "window contracts and the planar FORCE reference. Earlier receipts stay immutable.",
                    "entries": entries}
    (OUT / "evaluation-supersession-v3.json").write_bytes(E.canonical_bytes(supersession))
    lines = ["# RES-908 terminal disposition matrix (amendment 3)", "",
             "Rules v2 `0fb838a8` (unchanged) + amendment 3 `e3184aba` (file `c5b177d5`). Eight known manufactured "
             "development controls; C0/C1 software and manufactured-model evidence only; not blind, not empirical.", "",
             "| package | case | evaluation | verdict | terminal disposition |", "|---|---|---|---|---|"]
    for key in sorted(DISPOSITION):
        if key in V3["cases"]:
            c = V3["cases"][key]
            ev, verdict = c["evaluation"]["execution_id"], c["verdict"]
        else:
            c = V2["cases"][key]
            ev, verdict = c["execution_id"], c["verdict"]
        lines.append(f"| `{key.split('_')[1]}` | {key.split('_')[0]} | `{ev}` | {verdict} | {DISPOSITION[key]} |")
    lines += ["", "Implementation defects remaining in this bounded scope: none identified.", ""]
    (OUT / "disposition-matrix-v3.md").write_text("\n".join(lines), encoding="utf-8")
    return supersession


if __name__ == "__main__":
    print(json.dumps(build(), indent=1)[:400])
