"""Build the committed, verdict-only v2 disposition files from the git-ignored protected outcomes.

Reads: results-v2/phase-a-v2.json (observation domain, public) and protected-run/phase-b-outcomes-v2.json (ignored).
Writes: results-v2/phase-a-v2.md, results-v2/phase-b-v2-verdicts.json/.md, results-v2/disposition-matrix-v2.md.

The committed outputs carry statuses, row names, counts, tolerance identifiers, scope and identity labels only.
They never carry reference statistics, margins, discrepancies, errors or arrays. A check in build() asserts this.
"""

import json
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import run_phase_b_v2 as PB

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results-v2"

TOL_FOR = {
    "CLOCK_IDENT_A": "T_A_CLOCK_V2", "CLOCK_CONTAINMENT_B": "T_B_CLOCK",
    "OBSERVATION_IDENTITY_A": "T_A_IDENTITY_RECORD", "FORCE_SAMPLE_IDENTITY_A": "T_A_SAMPLE",
    "LPT_SAMPLE_IDENTITY_A": "T_A_SAMPLE", "GUIDE_ATTACHMENT_DISPLACEMENT_A": "T_A_GUIDE_ATTACHMENT",
    "CABLE_NOMINAL_CLAMPED_V1_A": "T_A_CABLE_NOMINAL_CLAMPED_V1", "CABLE_INTERVAL_V2_A": "T_A_CABLE_INTERVAL_V2",
    "CABLE_NO_VERTICAL_ON_REFUSAL_A": "EXACT", "SLACK_EVIDENCE_A": "EXACT", "REFUSAL_TABLE_B": "EXACT",
    "CABLE_CONTAINMENT_B": "T_B_PROJECTION", "CABLE_CONTAINMENT_B_PRE_RELEASE": "T_B_PROJECTION",
    "FORCE_STATS_B_PRE_RELEASE": "T_B_FORCE_MEAN_STAT", "EVENT_BRACKET_B": "T_B_EVENT",
}
SCOPE_FOR = {
    "CLOCK_IDENT_A": "LPT->FORCE relative clock map from device-native capture edges (observation domain)",
    "CLOCK_CONTAINMENT_B": "consumer relative map vs TRUE relative map from protected clocks (relative, not SI time)",
    "OBSERVATION_IDENTITY_A": "SOURCE stream identity (sample_index, gaps, canonical binary64 hashes)",
    "FORCE_SAMPLE_IDENTITY_A": "raw FORCE samples as emitted by the consumer",
    "LPT_SAMPLE_IDENTITY_A": "raw LPT samples as emitted by the consumer",
    "GUIDE_ATTACHMENT_DISPLACEMENT_A": "guide attachment displacement d_i - d_0",
    "CABLE_NOMINAL_CLAMPED_V1_A": "vertical attachment displacement, nominal (clamped polar estimator V1)",
    "CABLE_INTERVAL_V2_A": "vertical attachment displacement, sound interval (approved model)",
    "CABLE_NO_VERTICAL_ON_REFUSAL_A": "slack refusal: no vertical payload emitted",
    "SLACK_EVIDENCE_A": "DIAGNOSTICS slack refusal evidence (digest-verified)",
    "REFUSAL_TABLE_B": "(code, scope) refusal set against the explicit expectation table",
    "CABLE_CONTAINMENT_B": "protected attachment vertical displacement containment (full record)",
    "CABLE_CONTAINMENT_B_PRE_RELEASE": "protected attachment vertical displacement containment (pre-release window, release verdict)",
    "FORCE_STATS_B_PRE_RELEASE": "pre-release FORCE window statistics",
    "EVENT_BRACKET_B": "guide candidate event brackets",
}
EXPLAIN = {
    "NOT_EMITTED:FORCE_SAMPLE_IDENTITY_A": "consumer bundles carry no raw FORCE sample arrays",
    "NOT_EMITTED:LPT_SAMPLE_IDENTITY_A": "consumer bundles carry no raw LPT sample arrays",
    "NOT_EMITTED:OBSERVATION_IDENTITY_A": "observation_identity.json is present in the bundle but the frozen Phase A code does not compare it, so the row stays NOT_EMITTED (documented gap, not a verdict)",
    "NOT_EMITTED:GUIDE_ATTACHMENT_DISPLACEMENT_A": "consumer emits no LPT displacement array for the guide",
    "NOT_EMITTED:EVENT_BRACKET_B": "consumer emits no candidate brackets for the guide",
    "NOT_EMITTED:FORCE_STATS_B_PRE_RELEASE": "consumer emits full-window statistics only",
    "NOT_APPLICABLE:CLOCK_CONTAINMENT_B": "no coupled map by design (unbounded jitter refusal)",
    "NOT_APPLICABLE:CABLE_CONTAINMENT_B": "no vertical payload for this kind, or the release verdict uses the pre-release row",
    "NOT_APPLICABLE:EVENT_BRACKET_B": "no event reference for spatial packages (comparability table)",
    "NOT_WRITTEN:EVENT_BRACKET_B": "no candidate events normalized for cable packages (producer labels them generator-model reference)",
    "MODEL_DOMAIN_MISMATCH_NOT_COMPARED:FORCE_STATS_B_MODEL": "planar instrument chain not reproducible from truth alone",
}


def _class(name):
    if name.startswith("FORCE_STATS_B_MODEL") or name.endswith("_B") or name.startswith(("CLOCK_CONTAINMENT_B", "CABLE_CONTAINMENT_B", "EVENT_BRACKET_B", "FORCE_STATS_B", "REFUSAL_TABLE_B")):
        return "B"
    if name.startswith("FORCE_STATS_A") or name.endswith("_A") or "_A." in name:
        return "A"
    return "A"


def _base(name):
    return name.split(".")[0]


def _formula(name):
    base = _base(name)
    if name.startswith("FORCE_STATS_A."):
        metric = name.rsplit(".", 1)[1]
        return {"mean": "T_A_MEAN", "peak": "T_A_PEAK", "integral": "T_A_INTEGRAL"}[metric]
    if name.startswith("FORCE_STATS_B_MODEL."):
        metric = name.rsplit(".", 1)[1]
        return {"mean": "T_B_FORCE_MEAN_STAT", "peak": "T_B_FORCE_PEAK_STAT", "integral": "T_B_FORCE_INTEGRAL_STAT"}[metric]
    return TOL_FOR.get(base, "T_B_CLOCK" if base == "CLOCK_CONTAINMENT_B" else "NONE")


def _scope(name):
    if name.startswith("FORCE_STATS_A."):
        return "observation-domain FORCE " + name.rsplit(".", 1)[1] + " (" + name.split(".")[1] + ")"
    if name.startswith("FORCE_STATS_B_MODEL."):
        return "MODEL_REFERENCE_NOISELESS_V1 FORCE " + name.rsplit(".", 1)[1] + " (" + name.split(".")[1] + ")"
    return SCOPE_FOR.get(_base(name), _base(name))


def _ref_identity(name):
    base = _base(name)
    if base.startswith("FORCE_STATS_B_MODEL"):
        return "MODEL_REFERENCE_NOISELESS_V1 (producer analog_bin_average + butterworth2 + interp at protected instants); normalizer 1.1"
    if base in ("CLOCK_CONTAINMENT_B", "CABLE_CONTAINMENT_B", "CABLE_CONTAINMENT_B_PRE_RELEASE", "FORCE_STATS_B_PRE_RELEASE"):
        return "protected normalized reference (truth_normalizer 1.1)"
    if base == "EVENT_BRACKET_B":
        return "protected reference events (guide only)"
    if base == "REFUSAL_TABLE_B":
        return "explicit expectation table (spec cases.expected_refusals)"
    if base in ("SLACK_EVIDENCE_A", "CABLE_NO_VERTICAL_ON_REFUSAL_A"):
        return "public DIAGNOSTICS and refusal records (digest-verified)"
    if base == "OBSERVATION_IDENTITY_A":
        return "references_v2.sample_identity_record recomputed from SOURCE"
    return "independent exact-rational reference (references, references_v2) from public SOURCE"


def _rows(case_outcome):
    """(name, status) for every applicable row and every limitation, in the order the verdict used."""
    return E2.flatten_statuses(case_outcome["a_rows"]) + [
        (n, s) for n, s in PB.named_statuses([], case_outcome["b_rows"])]


def _explain(name, status):
    key = f"{status}:{_base(name)}"
    return EXPLAIN.get(key, "")


def build():
    outcomes = json.loads((PB.PROTECTED_RUN / PB.R2_COMBINED_NAME).read_text(encoding="utf-8"))
    publication = json.loads((PB.PROTECTED_RUN / PB.R2_PUBLICATION_NAME).read_text(encoding="utf-8"))
    phase_a = json.loads((RESULTS / "phase-a-v2.json").read_text(encoding="utf-8"))
    spec = json.loads((HERE / "spec-v2.json").read_text(encoding="utf-8"))
    pins = json.loads((HERE / "cohort-pins-v2.json").read_text(encoding="utf-8"))
    by_key = {c["case_key"]: c for c in pins["cases"]}
    spec_by_key = {c["case_key"]: c for c in spec["cases"]}
    summary_cases, counts, class_counts = {}, {}, {}
    matrix = []
    for key in sorted(outcomes["cases"]):
        item = outcomes["cases"][key]
        verdict = item["verdict"]
        rows = _rows(item)
        counts[verdict["verdict"]] = counts.get(verdict["verdict"], 0) + 1
        row_entries = []
        for name, status in rows:
            cls = _class(name)
            class_counts.setdefault(cls, {}).setdefault(status, 0)
            class_counts[cls][status] += 1
            entry = {"row": name, "class": cls, "status": status, "tolerance_id": _formula(name),
                     "scope": _scope(name), "reference_identity": _ref_identity(name),
                     "claim_ceiling": "C1_MANUFACTURED_MODELED_OBSERVATION" if status == "PASS" else "C0",
                     "limitation": _explain(name, status)}
            if name.startswith("REFUSAL_TABLE_B"):
                entry["refusal_correctness"] = status
            row_entries.append(entry)
        pub = publication.get(key, {})
        summary_cases[key] = {"case_key": key, "package_id": by_key[key]["package_id"],
                              "consumer_attempt_id": by_key[key]["consumer_attempt_id"],
                              "catalog_sha256": item.get("catalog_sha256"), "verdict": verdict["verdict"],
                              "verdict_name": item["verdict_name"], "applicable_rows": verdict["applicable_rows"],
                              "rows": {n: s for n, s in rows if s not in ("NOT_APPLICABLE",)},
                              "limitations": verdict["limitations"],
                              "execution_id": pub.get("execution_id"), "receipt_sha256": pub.get("receipt_sha256"),
                              "outcome_sha256": pub.get("outcome_sha256"), "readback": pub.get("readback"),
                              "supersedes_execution_id": item.get("supersedes_execution_id"),
                              "annotation": item.get("annotation")}
        matrix.append((key, row_entries))
    publication = {}
    for key in sorted(outcomes["cases"]):
        publication[key] = None
    phase_b = {"phase": "B_VERDICTS_V2", "rules_sha256": outcomes["rules_sha256"], "pins_sha256": outcomes["pins_sha256"],
               "gate": outcomes["gate"]["gate"], "admission": outcomes["admission"]["status"],
               "producer_binding": outcomes["producer_binding"]["status"],
               "case_verdict_counts": counts, "row_status_counts_by_class": class_counts,
               "run": "r2", "supersedes_run": "run1 (superseded; bytes retained, evaluator_default EXCLUDE)",
               "cases": summary_cases, "blindness_disclosure": spec["blindness_disclosure"],
               "known_development_controls": spec["known_development_controls"],
               "claim_ceiling": spec["claim_ceiling"], "tolerance_ids": sorted(spec["tolerances"])}
    _assert_verdict_only(phase_b)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "phase-b-v2-verdicts.json").write_bytes(E.canonical_bytes(phase_b))
    write_md_verdicts(phase_b)
    write_matrix(matrix, phase_b, spec)
    write_phase_a_md(phase_a, pins)
    return phase_b


def _assert_verdict_only(doc):
    def walk(x):
        if isinstance(x, float):
            raise AssertionError(f"protected-derived float in committed output: {x}")
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("reference", "margin_s", "abs_diff", "consumer", "max_error_s", "max_violation_m", "threshold",
                         "discrepancy", "informational", "B_total_s", "allowance_N", "reason"):
                    raise AssertionError(f"forbidden key in committed output: {k}")
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(doc)


def write_md_verdicts(doc):
    lines = ["# RES-908 v2 Phase B verdicts (committed, verdict-only)", "",
             f"Rules digest `{doc['rules_sha256']}`; pins `{doc['pins_sha256']}`; gate {doc['gate']}; admission {doc['admission']}; producer binding {doc['producer_binding']}.", "",
             "Case verdicts: " + ", ".join(f"{k} {v}" for k, v in sorted(doc["case_verdict_counts"].items())) + ".", "",
             "| case | verdict | applicable rows | not-pass rows | limitations |", "|---|---|---|---|---|"]
    for key, c in doc["cases"].items():
        not_pass = [f"{n}:{s}" for n, s in c["rows"].items() if s not in ("PASS",) and s != "NOT_APPLICABLE" and not any(n == l.split(":")[0] for l in c["limitations"])]
        lines.append(f"| {key} | {c['verdict']} | {c['applicable_rows']} | {', '.join(not_pass) or '-'} | {', '.join(c['limitations']) or '-'} |")
    for key, c in doc["cases"].items():
        if c.get("annotation"):
            ann = c["annotation"]
            lines += ["", f"Annotation on {key}: **{ann['code']}** (row {ann['failing_row']}). The FAIL is the frozen verdict; the annotation only records the conflict.",
                      "Clauses: " + "; ".join(f"{k}: {v}" for k, v in ann["clauses"].items()) + ".",
                      "Scientific checks that pass: " + "; ".join(ann["passing_scientific_checks"]) + "."]
    lines += ["", "Row status counts by class: " + json.dumps(doc["row_status_counts_by_class"], sort_keys=True) + ".", "",
              "## Blindness", "", doc["blindness_disclosure"], "", "## Known development controls", "", doc["known_development_controls"], "",
              f"Claim ceiling: {doc['claim_ceiling']}. Any case that is not PASS is C0.", ""]
    (RESULTS / "phase-b-v2-verdicts.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_matrix(matrix, doc, spec):
    lines = ["# RES-908 v2 disposition matrix", "",
             f"Rules digest `{doc['rules_sha256']}` (rules 2.0.1). Pins `{doc['pins_sha256']}`. Admission {doc['admission']}, producer binding {doc['producer_binding']}, protected gate {doc['gate']}.",
             "Verdicts are per case: PASS only if every applicable row passes. Limitations are listed and never counted as PASS.", "",
             "Refusal correctness: REFUSAL_TABLE_B compares the emitted (code, scope) pairs with the explicit expectation table (EXACT).", "",
             "## Blindness", "", spec["blindness_disclosure"], "",
             "## Known development controls", "", spec["known_development_controls"], ""]
    for key, entries in matrix:
        case = doc["cases"][key]
        lines += [f"## {key}", "", f"Verdict **{case['verdict']}** ({case['verdict_name']}). Claim ceiling C0 (not PASS), spec ceiling {spec['claim_ceiling']}.",
                  f"Execution `{case.get('execution_id')}`; receipt sha256 `{case.get('receipt_sha256')}`; readback {case.get('readback')}.", ""]
        if case.get("annotation"):
            ann = case["annotation"]
            lines += [f"**Annotation {ann['code']}** on {ann['failing_row']}: the frozen FAIL is kept, and the case verdict is not changed by the annotation.",
                      "", "Clauses in conflict:"]
            lines += [f"- {k}: {v}" for k, v in ann["clauses"].items()]
            lines += ["", "Scientific checks that pass:"] + [f"- {c}" for c in ann["passing_scientific_checks"]] + [""]
        lines += [
                  "| row | class | scope | numerical reference identity | tolerance | verdict | refusal correctness | limitation |",
                  "|---|---|---|---|---|---|---|---|"]
        for e in entries:
            lines.append(f"| {e['row']} | {e['class']} | {e['scope']} | {e['reference_identity']} | {e['tolerance_id']} | {e['status']} | {e.get('refusal_correctness', '-')} | {e['limitation'] or '-'} |")
        lines.append("")
    (RESULTS / "disposition-matrix-v2.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_phase_a_md(phase_a, pins):
    lines = ["# RES-908 v2 Phase A (observation domain, public data only)", "",
             f"Rules digest `{phase_a['spec_rules_sha256']}`. Admission **{phase_a['admission']['status']}**.", ""]
    for key, rows in sorted(phase_a.get("cases", {}).items()):
        lines += [f"## {key}", "", "| row | status |", "|---|---|"]
        lines += [f"| {r['quantity']} | {r['status']} |" for r in rows]
        lines.append("")
    (RESULTS / "phase-a-v2.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
