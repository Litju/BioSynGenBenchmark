"""RES-908 Phase B gate runner (protected comparisons).

Run: RES908_PROTECTED_PHASE=1 PYTHONPATH=<worktree> <venv python> -m evaluation.res908.run_phase_b

The gate in evaluate.run_protected_conformance checks the environment flag and the spec hash, then loads
each case's protected reference from the lake protected store. In this run the store holds no registered
references, so the gate stops with ProtectedReferenceUnavailable and no protected value is read. Items that
do not need protected data are determined from the consumer bundles (for example, a clock that was never
emitted cannot be contained). Everything else is recorded as BLOCKED_PROTECTED_REFERENCE.
"""

import json
import os
from pathlib import Path

from . import evaluate as E
from .consumer_bundles import LAKE_ROOT
from .run_phase_a import build_adapter, run as run_phase_a

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
B_QUANTITIES = ("CLOCK_CONTAINMENT_B", "CABLE_CONTAINMENT_B", "FORCE_STATS_B_MODEL", "EVENT_BRACKET_B")


def determine_b_row(case, quantity, adapter, phase_a_rows):
    """Status for one B quantity, using only consumer-bundle facts. Protected data is never needed here."""
    key = case["case_key"]
    expected = case["expected_outcomes"][quantity]["expected"]
    if quantity == "EVENT_BRACKET_B":
        if adapter.event_brackets(key) is None:
            return "NOT_EMITTED", "no event brackets emitted by the consumer bundle"
        return "BLOCKED_PROTECTED_REFERENCE", "brackets emitted; reference instants are protected"
    if quantity == "CLOCK_CONTAINMENT_B":
        if expected == "NOT_APPLICABLE_REFUSED":
            clock = [r for r in phase_a_rows if r["quantity"] == "CLOCK_IDENT_A"][0]
            ok = clock["status"] == "PASS"
            return ("NOT_APPLICABLE" if ok else "FAIL"), "consumer refused the clock; no coupled map emitted"
        try:
            adapter.clock_identification(key)
        except E.NotEmitted as exc:
            return "NOT_EMITTED", f"no clock receipt to contain ({exc})"
        return "BLOCKED_PROTECTED_REFERENCE", "true relative map needs protected clock parameters"
    if quantity == "CABLE_CONTAINMENT_B":
        payload = adapter._cable(key) if case["kind"] != "PLANAR_CONSTRAINED_GUIDE" else None
        if isinstance(payload, dict) and "refusal" in payload:
            return "NOT_APPLICABLE", "whole-record cable refusal; no vertical emitted"
        return "BLOCKED_PROTECTED_REFERENCE", "protected attachment height and solver frames needed"
    if quantity == "FORCE_STATS_B_MODEL":
        return "BLOCKED_PROTECTED_REFERENCE", "model values need protected true sample times"
    raise RuntimeError(quantity)


def run():
    spec = E.load_spec()
    environ = os.environ
    gate = {"flag_RES908_PROTECTED_PHASE": environ.get(E.PHASE_ENV), "spec_sha256": spec["spec_sha256"]}
    phase_a = run_phase_a()
    adapter = build_adapter(spec)
    try:
        E.run_protected_conformance(spec, LAKE_ROOT, None, adapter, expected_sha256=spec["spec_sha256"],
                                    environ=environ)
        gate["state"] = "PASSED_UNEXPECTED_RUN_COMPLETED"
    except E.ProtectedPhaseRefused as exc:
        gate["state"] = "REFUSED_GATE"
        gate["reason"] = str(exc)
    except E.ProtectedReferenceUnavailable as exc:
        gate["state"] = "GATE_PASSED_REFERENCES_UNAVAILABLE"
        gate["reason"] = str(exc)
    rows = {}
    for case in spec["cases"]:
        key = case["case_key"]
        case_rows = []
        for quantity in B_QUANTITIES:
            if quantity not in case["expected_outcomes"]:
                continue
            status, reason = determine_b_row(case, quantity, adapter, phase_a["cases"][key])
            case_rows.append(dict(quantity=quantity, cls="B", status=status, expected=case["expected_outcomes"][quantity]["expected"],
                                  reason=reason))
        rows[key] = case_rows
    return gate, rows


if __name__ == "__main__":
    gate, rows = run()
    RESULTS.mkdir(exist_ok=True)
    report = {
        "phase": "B_PROTECTED_CONFORMANCE",
        "spec_sha256": gate["spec_sha256"],
        "gate": gate,
        "cases": rows,
        "protected_values_read": 0,
        "unlock_requirements": [
            "reference steward registers each case's protected reference object in the lake protected store",
            "protected key names confirmed from producer code: frames[].t and frames[].bar_frame (spec: resolve_at_protected_phase_from_code)",
            "spatial force filter model and event brackets confirmed (PREP_REPORT open items)",
        ],
    }
    out = RESULTS / "phase-b.json"
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": gate}, indent=1))
    for key, rs in rows.items():
        print(key, [(r["quantity"], r["status"]) for r in rs])
    print("wrote", out)
