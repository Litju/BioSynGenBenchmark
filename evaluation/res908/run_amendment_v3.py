"""RES-908 amendment 3 run (protected phase). Order of operations; any refusal stops before protected files open:

  1. gate: RES908_PROTECTED_PHASE=1, the expected amendment rules digest, and the v2 spec still intact
  2. per-case pins (cohort-pins-v3.json) and per-case admission against the published bundles
  3. per amended case: protected reference, v2 rows replayed with the v2 functions (slack evidence row as corrected
     by slack-correction-v1), each replaced v2 row removed, amended rows added, verdict
  4. carried attempts: replayed v2 statuses must equal the published v2 statuses (else the case is INCOMPLETE)
  5. outcomes and receipts only under the git-ignored protected-run/v3; publish-evaluation; byte readback
"""

import hashlib
import json
import os
import subprocess
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2
from . import evaluate_v3 as E3
from . import model_reference as MR
from . import references_v2 as V
from . import run_phase_b_v2 as PB
from . import run_slack_correction as RSC
from . import truth_normalizer as TN

HERE = Path(__file__).resolve().parent
RUN_DIR = HERE / "protected-run" / "v3"
REPO_ROOT = HERE.parents[1]
P2B_ROOT = Path("E:/Data/Projects/plate2bar-instrument")
P2B_PYTHON = P2B_ROOT / ".venv/Scripts/python.exe"
AMENDED = ("guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0", "slack_bce24d2c", "release_02b17a33")
PLANAR = ("guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0", "slack_bce24d2c")
EVENTS = ("guide_827b4359", "jitter_9f0b6d0a")
NEW_ATTEMPT = ("guide_827b4359", "jitter_9f0b6d0a")
# Published v2 outcomes whose statuses a carried-attempt replay must reproduce (slack: the corrected outcome).
PUBLISHED_V2 = {"taut_bd2bd8c0": "res908v2-taut_bd2bd8c0-2b88c2b6ccd9-r2-7705d350c730",
                "slack_bce24d2c": "res908-slack_bce24d2c-posteval-bd0738cb491f",
                "release_02b17a33": "res908v2-release_02b17a33-2b88c2b6ccd9-r2-493c748a6185"}
# Rows the frozen amendment replaces, per case (make_spec_v3 rows.*.replaces_v2_row). Every other v2 row is carried.
REPLACED = {"guide_827b4359": {"FORCE_STATS_B_MODEL", "EVENT_BRACKET_B"},
            "jitter_9f0b6d0a": {"FORCE_STATS_B_MODEL", "EVENT_BRACKET_B"},
            "taut_bd2bd8c0": {"FORCE_STATS_B_MODEL"},
            "slack_bce24d2c": {"FORCE_STATS_B_MODEL"},
            "release_02b17a33": {"FORCE_STATS_B_PRE_RELEASE"}}


def gate(environ, expected_rules_sha256):
    if environ.get(E2.PHASE_ENV) != "1":
        raise E.ProtectedPhaseRefused(f"{E2.PHASE_ENV} must be '1'")
    spec3, file3 = E3.load_spec_v3()
    if expected_rules_sha256 != spec3["spec_rules_sha256"]:
        raise E.ProtectedPhaseRefused("expected amendment rules digest differs")
    spec2, file2 = E2.load_spec_v2()
    if spec2["spec_rules_sha256"] != spec3["amends"]["rules_sha256"] or file2 != spec3["amends"]["spec_file_sha256"]:
        raise E.SpecIntegrityError("v2 specification differs from the one the amendment amends")
    return spec2, spec3, file3


def _published_statuses(lake_root, execution_id):
    pub = json.loads(E2._guarded_read(Path(lake_root, "evaluations/protected", execution_id + ".json")))
    receipt = json.loads(E2._read_stored(lake_root, pub["manifest"]))
    outcome = json.loads(E2._read_stored(lake_root, receipt["outcomes"]))
    return dict(PB.named_statuses(outcome["a_rows"], outcome["b_rows"])), receipt


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True).stdout.strip()


def release_window(case, adapter, lake_root, ref, manifest, streams, work):
    """Evaluator-controlled product window computation over the evaluator-selected pre-release window."""
    key = case["case_key"]
    force = streams["force"]
    positions = V.select_prerelease_window([ref["force_true_times_s"][s] for s in force["sample_index"]],
                                           ref["release_time_s"])
    if len(positions) < 2:
        return {"FORCE_STATS_B_PRE_RELEASE": {"status": "NOT_EMITTED", "reason": "pre-release window < 2 samples"}}, []
    first, last = force["sample_index"][positions[0]], force["sample_index"][positions[-1]]
    bundle = adapter.bundle(key)
    declared = {i["path"]: i["original_sha256"] for i in bundle.read("consumption.json")["declared_inputs"]}
    force_sha = case["source_streams"]["force"]["sha256"]
    manifest_sha = case["source_manifest"]["sha256"]
    if declared.get("SOURCE/streams/force.csv") != force_sha or declared.get("SOURCE/manifest.json") != manifest_sha:
        raise E2.AdmissionRefused(f"{key}: window inputs differ from the consumer's declared inputs")
    work.mkdir(parents=True, exist_ok=True)
    execution_tag = f"res908v3-{key}-window"
    request = {"recording_id": case["case_id"], "package_id": case["package_id"],
               "source_manifest_sha256": manifest_sha, "force_stream_sha256": force_sha,
               "first_sample_index": first, "last_sample_index": last,
               "selection_authority": "EVALUATOR_SELECTED_RETROSPECTIVE",
               "selection_reference": f"{execution_tag}: true instants before the scheduled release command",
               "package_family": "SPATIAL_HOLD"}
    (work / "window-request.json").write_bytes(E.canonical_bytes(request))
    (work / "manifest.json").write_bytes(E.load_source_bytes(lake_root, case["source_manifest"]))
    (work / "force.csv").write_bytes(E.load_source_bytes(lake_root, case["source_streams"]["force"]))
    proc = subprocess.run([str(P2B_PYTHON), "scripts/corpus/lake_window_request.py", "--request",
                           str(work / "window-request.json"), "--manifest", str(work / "manifest.json"),
                           "--force-csv", str(work / "force.csv"), "--out", str(work / "window-result.json")],
                          cwd=P2B_ROOT, capture_output=True, text=True)
    result = json.loads((work / "window-result.json").read_bytes())
    if proc.returncode != 0:
        return {"FORCE_STATS_B_PRE_RELEASE": {"status": "NOT_EMITTED", "reason": f"window refused {result}"}}, []
    natives = sorted({h["native_receipt"]["native_extension_sha256"] for h in result["results"]})
    if result["window_samples"] != len(positions) or result.get("gap_count_in_window", 0) != 0:
        raise E.SpecIntegrityError(f"{key}: window computation selected {result['window_samples']} samples, "
                                   f"expected {len(positions)}")
    identity = {"kind": "EVALUATOR_CONTROLLED_PRODUCT_WINDOW_COMPUTATION",
                "computation_id": result["computation_id"], "request_sha256": result["request_sha256"],
                "plate2bar_revision": _git(P2B_ROOT, "rev-parse", "HEAD"),
                "plate2bar_tree_clean": _git(P2B_ROOT, "status", "--porcelain", "--", "src", "scripts") == "",
                "native_extension_sha256": natives, "selection_authority": request["selection_authority"],
                "window_samples": result["window_samples"], "window": [first, last],
                "result_sha256": hashlib.sha256((work / "window-result.json").read_bytes()).hexdigest(),
                "claim": "not a consumer release detection; the window is evaluator-selected and retrospective"}
    stats = E3.window_statistics(result["results"])
    a_rows = [E3.pre_release_window_a(stats, force, positions)]
    consumer_fo = bundle.read("force_observation.json")
    consumer_desc = consumer_fo.get("full_record", consumer_fo).get("descriptor_sha256")
    a_rows.append(E2._row("PRE_RELEASE_DESCRIPTOR_IDENTITY_A",
                          "PASS" if consumer_desc == result["descriptor_sha256"] else "FAIL", tolerance="EXACT"))
    instants = [ref["force_true_times_s"][force["sample_index"][p]] for p in positions]
    model = MR.noiseless_force_model(ref["latent"]["edges_s"], ref["latent"]["loads_n"], instants)
    adc_step, saturation = TN.adc_declaration(case["kind"], manifest)
    if set(saturation) & set(range(first, last + 1)):
        b = {"status": "NOT_EMITTED", "reason": "SATURATION_PRESENT"}
    else:
        sigma = float(manifest["force"]["noise_sd_n"])
        times = [force["time_s"][p] for p in positions]
        b = {"model": MR.NAME, "computation": identity,
             "result": E3.force_stats_v3(stats, model, times, {"left": sigma, "right": sigma}, adc_step)}
    return {"FORCE_STATS_B_PRE_RELEASE": b}, a_rows


def run(lake_root=E2.LAKE_ROOT_DEFAULT, expected_rules_sha256=None, environ=None, publish=False):
    environ = os.environ if environ is None else environ
    spec2, spec3, file3 = gate(environ, expected_rules_sha256)
    if _git(P2B_ROOT, "status", "--porcelain", "--", "src", "scripts") != "":
        raise E.ProtectedPhaseRefused("Plate2Bar product tree is not clean at the pinned revision")
    pins = E3.load_pins_v3(spec3)
    by_key = {p["case_key"]: p for p in pins["cases"]}
    cases = {c["case_key"]: dict(c, consumer_attempt_id=by_key[c["case_key"]]["consumer_attempt_id"],
                                 projection_id=by_key[c["case_key"]]["projection_id"])
             for c in spec2["cases"] if c["case_key"] in AMENDED}
    counts = {k: PB._count_rows(lake_root, c) for k, c in cases.items()}
    adapter = E2.ConsumerAdapterV2({k: c["consumer_attempt_id"] for k, c in cases.items()}, counts)
    superseded = E2.load_supersession(lake_root)
    reasons = []
    for key, case in cases.items():
        reasons += E3.admit_case_v3(case, by_key[key], adapter.admission_record(key), superseded)
    if reasons:
        raise E2.AdmissionRefused("; ".join(reasons))
    spatial = next(c for c in spec2["cases"] if c["kind"].startswith("SPATIAL"))
    binding = E2.producer_binding_check(E.load_source_bytes(lake_root, spatial["source_manifest"]))
    if binding["status"] != "BOUND":
        raise E2.AdmissionRefused(binding["reason"])

    outcomes = {}
    for key in AMENDED:
        case = cases[key]
        manifest_bytes = E.load_source_bytes(lake_root, case["source_manifest"])
        manifest = json.loads(manifest_bytes)
        loaded = E2.load_protected_reference(lake_root, case["package_id"], case["kind"], PB._expected_binding(case))
        ref = E2.normalize_writer_document(case["kind"], loaded, manifest_bytes, case["case_id"])
        streams = E2.source_streams(lake_root, case)
        a_rows = E2.case_a_rows(case, lake_root, adapter)
        if key == RSC.json.loads(RSC.CORRECTION_PATH.read_bytes())["case_key"]:
            idx = [i for i, r in enumerate(a_rows) if r.get("quantity") == "SLACK_EVIDENCE_A"]
            a_rows[idx[0]] = RSC.producer_slack_row(case, lake_root)
        b_rows = PB.run_case_b(case, adapter, lake_root, ref, manifest)
        replay = None
        if key in PUBLISHED_V2:
            published, _ = _published_statuses(lake_root, PUBLISHED_V2[key])
            mine = dict(PB.named_statuses(a_rows, b_rows))
            diffs = sorted(n for n in set(published) | set(mine)
                           if published.get(n) != mine.get(n) and n.split(".")[0] not in REPLACED[key])
            replay = {"published_execution_id": PUBLISHED_V2[key], "consistent": not diffs, "differences": diffs}
        for name in REPLACED[key]:
            if name not in b_rows:
                raise E.SpecIntegrityError(f"{key}: replaced v2 row {name} absent before replacement")
            b_rows.pop(name)
        if key in PLANAR:
            b_rows.update(E3.planar_force_rows(case, adapter, loaded, manifest, streams))
        if key in EVENTS:
            a_rows.append(E3.guided_events_a(case, adapter, streams, manifest))
            ref_doc = json.loads(loaded["files"]["truth-reference"]["bytes"].decode("utf-8"))
            b_rows["EVENT_BRACKET_B"] = E3.event_bracket_b(case, adapter, ref_doc)
        if key == "release_02b17a33":
            rows, extra_a = release_window(case, adapter, lake_root, ref, manifest, streams, RUN_DIR / key)
            b_rows.update(rows)
            a_rows.extend(extra_a)
        verdict = E2.case_verdict(PB.named_statuses(a_rows, b_rows))
        if replay is not None and not replay["consistent"]:
            verdict = dict(verdict, verdict="INCOMPLETE", replay_inconsistent=replay["differences"])
        outcomes[key] = {"kind": "RES908AmendmentV3Outcome", "case_key": key,
                         "amendment_rules_sha256": spec3["spec_rules_sha256"], "amendment_file_sha256": file3,
                         "v2_rules_sha256": spec2["spec_rules_sha256"], "attempt_id": case["consumer_attempt_id"],
                         "catalog_sha256": loaded["catalog_sha256"], "evaluator_commit": _git(REPO_ROOT, "rev-parse", "HEAD"),
                         "v2_replay": replay, "a_rows": a_rows, "b_rows": b_rows, "verdict": verdict,
                         "verdict_name": "PROTECTED_CASE_" + verdict["verdict"]}

    out_dir = RUN_DIR / "outcomes"
    out_dir.mkdir(parents=True, exist_ok=True)
    published = {}
    for key, outcome in outcomes.items():
        data = E.canonical_bytes(outcome)
        sha = hashlib.sha256(data).hexdigest()
        path = out_dir / f"{key}.json"
        path.write_bytes(data)
        execution_id = f"res908v3-{key}-{file3[:12]}-{sha[:12]}"
        receipt = E2.build_evaluation_receipt(
            execution_id=execution_id, spec_file_sha256=file3,
            result_bundle_sha256=E2.result_publication_manifest(lake_root, outcome["attempt_id"]),
            catalog_sha256=outcome["catalog_sha256"], outcomes_bytes=data, disposition=outcome["verdict_name"])
        receipt_bytes = E.canonical_bytes(receipt)
        receipt_path = RUN_DIR / "receipts" / f"{execution_id}.json"
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_bytes(receipt_bytes)
        entry = {"execution_id": execution_id, "outcome_sha256": sha, "attempt_id": outcome["attempt_id"],
                 "verdict": outcome["verdict_name"], "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest()}
        if publish:
            if not Path(lake_root, "evaluations/protected", execution_id + ".json").exists():
                E2.publish_evaluation_cli(lake_root, outcome["attempt_id"], receipt_path, E3.SPEC_V3_PATH, path,
                                          REPO_ROOT, str(Path(REPO_ROOT, ".venv/Scripts/python.exe")))
            rb = E2.readback_evaluation(lake_root, execution_id, receipt_bytes, E3.SPEC_V3_PATH.read_bytes(), data)
            entry.update(readback=rb["status"], readback_checks=rb["checks"])
        published[key] = entry
    (RUN_DIR / "publication-v3.json").write_bytes(E.canonical_bytes(published))
    return {"outcomes": outcomes, "published": published}


def public_summary(outcomes, published):
    """Committed summary: verdicts, row statuses and identities only (no reference values)."""
    cases = {}
    for key, o in outcomes.items():
        named = PB.named_statuses(o["a_rows"], o["b_rows"])
        cases[key] = {"attempt_id": o["attempt_id"], "catalog_sha256": o["catalog_sha256"],
                      "verdict": o["verdict"]["verdict"], "rows": sorted(f"{n}:{s}" for n, s in named),
                      "v2_replay_consistent": None if o["v2_replay"] is None else o["v2_replay"]["consistent"],
                      "evaluation": published.get(key)}
    return {"phase": "RES908_AMENDMENT_V3", "cases": cases}
