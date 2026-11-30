"""RES-908 Phase A runner: observation-domain (class A) comparisons plus non-protected refusal dispositions.

Run: PYTHONPATH=<worktree> <venv python> -m evaluation.res908.run_phase_a
Reads only SOURCE observations, DIAGNOSTICS capture device edges (allowlisted loader), finalized consumer
result bundles (hash-verified) and the supersession records. Never opens TRUTH or reference values.
"""

import json
import sys
from pathlib import Path

from . import evaluate as E
from . import references as R
from .consumer_bundles import LAKE_ROOT, OBJECT_ROOT, TYPED_SCOPE_CODES, LakeConsumerResultAdapter

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"

# Case key -> finalized attempt (the 8 in-scope consumer attempts at 17437d00, one native build).
CASE_ATTEMPTS = {
    "guide_827b4359": "plate2bar-68b937d411bd-17437d00-2a86e2946802",
    "jitter_9f0b6d0a": "plate2bar-775d6ccc9310-17437d00-a6c7d469f24f",
    "slack_bce24d2c": "plate2bar-1bafa0c37939-17437d00-7c23481943e1",
    "taut_bd2bd8c0": "plate2bar-6b9df927a286-17437d00-bcd7fb8870e8",
    "spatial_ea5349b7": "plate2bar-e226e5f3ab4e-17437d00-28b356818851",
    "spatial_bff17ec3": "plate2bar-e80210d1da95-17437d00-041ca2e1e01b",
    "spatial_19759f46": "plate2bar-bf0047ed8081-17437d00-4b59fa6017c3",
    "release_02b17a33": "plate2bar-73ce66cf8b20-17437d00-073a1e0b11b9",
}
SUPERSESSION = {
    "v1": "E:/Data/Lake/Biomechanics/results/plate2bar/SUPERSESSION/ml976-supersession-v1.json",
    "v2": "E:/Data/Lake/Biomechanics/results/plate2bar/SUPERSESSION/ml976-supersession-v2.json",
}
MECHANICS_CLAIM_CLASSES = frozenset({"SYSTEM_COM", "BAR_COM", "POWER", "COUPLED_MECHANICS", "GRF_POWER",
                                     "SYSTEM_MECHANICS", "IMPULSE"})


def _object(sha):
    return json.loads(Path(OBJECT_ROOT, sha[:2], sha).read_bytes().decode("utf-8"))


def verify_supersession(in_scope_attempts, spec):
    """Every superseded attempt is excluded; no in-scope attempt is superseded; single replacement head."""
    superseded, records = set(), {}
    for name, pointer in SUPERSESSION.items():
        index = json.loads(Path(pointer).read_bytes().decode("utf-8"))
        obj = Path(LAKE_ROOT, index["object"])
        if obj.exists() is False:
            raise RuntimeError(f"supersession object missing for {name}")
        record = _object(index["record_sha256"])
        records[name] = {"record_id": record["record_id"], "entries": len(record["entries"]),
                         "evaluator_default": record["evaluator_default"]}
        for e in record["entries"]:
            superseded.add(e["superseded_attempt_id"])
    spec_excluded = {e["attempt_id"] for e in spec["consumer"]["superseded_attempts_excluded"]}
    in_scope = set(in_scope_attempts)
    return {
        "records": records,
        "spec_excluded_all_in_superseded_index": sorted(spec_excluded) == sorted(spec_excluded & superseded),
        "spec_excluded_count": len(spec_excluded),
        "superseded_index_count": len(superseded),
        "in_scope_superseded": sorted(in_scope & superseded),
        "all_in_scope_unsuperseded": not (in_scope & superseded),
    }


def refusal_rows(case, adapter):
    key = case["case_key"]
    refusals = adapter.refusal_codes(key)
    codes = [r["code"] for r in refusals]
    exp = case["expected_outcomes"]
    rows = []
    expected = exp["REFUSAL_CODE_MATCH_B"]["expected"]
    if expected.startswith("REFUSED_WITH:"):
        want = expected.split(":", 1)[1]
        status = "PASS" if want in codes else "FAIL"
        detail = dict(expected_code=want, observed_codes=codes)
    elif expected.startswith("NO_REFUSAL_REQUIRED"):
        unexpected = sorted({c for c in codes if c not in TYPED_SCOPE_CODES})
        status = "PASS" if not unexpected else "FAIL"
        detail = dict(unexpected_codes=unexpected, typed_scope_codes_observed=sorted(set(codes) & TYPED_SCOPE_CODES))
    else:
        raise RuntimeError(f"unknown refusal expectation {expected}")
    rows.append(dict(quantity="REFUSAL_CODE_MATCH_B", cls="B", status=status, expected=expected,
                     tolerance="EXACT", **detail))
    if "ANALYTICAL_MECHANICS" in exp:
        analysis = adapter.bundle(key).read("analysis.json") if adapter.bundle(key).has("analysis.json") else {}
        claims = set()
        for run in (analysis.get("analysis", {}) or {}).get("results", []):
            for r in run.get("results", []):
                claims.add(r.get("claim_class"))
        emitted = sorted(c for c in claims if c in MECHANICS_CLAIM_CLASSES)
        typed = "MECHANICAL_OBSERVABILITY_INSUFFICIENT" in codes
        status = "PASS" if typed and not emitted else "FAIL"
        rows.append(dict(quantity="ANALYTICAL_MECHANICS", cls="B", status=status,
                         expected=exp["ANALYTICAL_MECHANICS"]["expected"], tolerance="typed refusal or admitted evidence",
                         typed_refusal_observed=typed, mechanics_claims_emitted=emitted))
    if "POST_RELEASE_MECHANICS" in exp:
        typed = "MECHANICAL_OBSERVABILITY_INSUFFICIENT" in codes
        rows.append(dict(quantity="POST_RELEASE_MECHANICS", cls="B", status="PASS" if typed else "FAIL",
                         expected="TYPED_REFUSAL", typed_refusal_observed=typed))
    if "COM_3D_POWER" in exp:
        scoped = sorted({r["scope"] for r in refusals if r["code"] == "SCOPE_NOT_ADMITTED"})
        ok = bool({"POWER", "SYSTEM_COM"} & set(scoped))
        rows.append(dict(quantity="COM_3D_POWER", cls="B", status="PASS" if ok else "FAIL",
                         expected="TYPED_REFUSAL", scope_refusals_observed=scoped))
    return rows


def build_adapter(spec):
    """Adapter for the 8 in-scope attempts, with SOURCE sample counts and package checks against the spec."""
    adapter = LakeConsumerResultAdapter(CASE_ATTEMPTS, {})
    for case in spec["cases"]:
        adapter.sample_counts[case["case_key"]] = len(
            E.load_source_csv(LAKE_ROOT, case["source_streams"]["force"])["force_left_N"])
        bundle = adapter.bundle(case["case_key"])
        if bundle.package != case["package_id"]:
            raise RuntimeError(f"{case['case_key']}: bundle package {bundle.package} != spec {case['package_id']}")
    return adapter


def run():
    spec = E.load_spec()
    lake = LAKE_ROOT
    adapter = build_adapter(spec)
    supersession = verify_supersession(CASE_ATTEMPTS.values(), spec)
    report = E.run_observation_domain(spec, lake, adapter)
    for case in spec["cases"]:
        key = case["case_key"]
        for row in report["cases"][key]:
            row.setdefault("cls", "A")
        report["cases"][key] = report["cases"][key] + refusal_rows(case, adapter)
        for row in report["cases"][key]:
            row["expected"] = row.get("expected", case["expected_outcomes"].get(row["quantity"], {}).get("expected"))
    report["supersession"] = supersession
    report["attempts"] = CASE_ATTEMPTS
    report["spec_sha256"] = spec["spec_sha256"]
    return report


if __name__ == "__main__":
    report = run()
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "phase-a.json"
    out.write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")
    counts = {}
    for key, rows in report["cases"].items():
        for row in rows:
            counts[(row.get("cls", "A"), row["status"])] = counts.get((row.get("cls", "A"), row["status"]), 0) + 1
    print(json.dumps({"binding": report["binding"], "supersession": report["supersession"]["in_scope_superseded"],
                      "counts": {f"{c}:{s}": n for (c, s), n in sorted(counts.items())}}, indent=1))
    print("wrote", out)
