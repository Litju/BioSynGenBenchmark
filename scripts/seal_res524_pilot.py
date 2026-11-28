"""Seal the two qualified replicas of the frozen, three-case RES-524 pilot."""

import argparse
from bisect import bisect_right
import csv
import json
from pathlib import Path
import platform
import re
import shutil

from biosyngen_benchmark.paired_source import digest, require, strict_json, verify_source
from scripts.execute_res524_pilot import COMMIT, CONFIG_SHA, CONTRACT, COUNT, SEED, TREE

BOUNDED = "BOUNDED_CAPTURE_MAPPING"
REFUSED = "REFUSED_UNBOUNDED_SAMPLE_JITTER"
GUIDE = "NOT_APPLICABLE_CONSTRAINED_VERTICAL_GUIDE"
EXPECTED = (("guided_vertical", BOUNDED, GUIDE), ("deadlift", BOUNDED, "PASS"),
            ("guided_vertical", REFUSED, GUIDE))


def read(path):
    return strict_json(path.read_text(encoding="utf-8"))


def write(path, document):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(document, output, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")


def inventory(root, namespaces):
    return {path.relative_to(root).as_posix(): {"sha256": digest(path), "bytes": path.stat().st_size}
            for name in namespaces for path in sorted((root / name).rglob("*")) if path.is_file()}


def guide_witness(source, reference, manifest, notes):
    """Independent radial-distance identity, with replayed acquisition reference."""
    lpt = manifest["lpt_stream"]
    require((lpt["cable_direction"], lpt["frame_id"], lpt["positive_direction"],
             lpt["angle_correction"], lpt["attachment_point"], lpt["zero_reference"]) ==
            ("CONSTRAINED_VERTICAL_GUIDE", "LAB_VERTICAL_Z_UP", "UP", "NONE",
             "BAR_COLLAR", "FIRST_ACQUIRED_ENCODER_SAMPLE"), "GUIDE_GEOMETRY_METADATA_MISMATCH")
    require(notes["apparatus"] == "IDEAL_VERTICAL_GUIDE_TWO_MASS_APPARATUS", "GUIDE_APPARATUS_MISMATCH")
    times, heights = reference["physics_times_s"], reference["attachment_vertical_m"]
    sample_times = reference["lpt_true_sample_times_s"]
    count_m = notes["lpt_encoder_resolution_m"]
    zero_m = notes["observed_encoder_zero_m"]

    def length(t):
        require(times[0] <= t <= times[-1], "GUIDE_EXTRAPOLATION_REFUSED")
        k = min(bisect_right(times, t) - 1, len(times) - 2)
        weight = (t - times[k]) / (times[k + 1] - times[k])
        result = heights[k] * (1 - weight) + heights[k + 1] * weight
        require(result > 0, "GUIDE_ATTACHMENT_NOT_ABOVE_ANCHOR")
        return result

    # In this nominal guide, a conservative speed bound is below 6 m/s reel
    # retraction throughout. The floor-quantized absolute reading is one-sided.
    require(max(abs(b - a) / (v - u) for a, b, u, v in
                zip(heights, heights[1:], times, times[1:])) < 6.0,
            "GUIDE_TAUT_CABLE_PRECONDITION_FAILED")
    with (source / "streams/lpt.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        absolute_m = float(row["displacement_m"]) + zero_m
        error = length(sample_times[int(row["sample_index"])]) - absolute_m
        require(-1e-12 <= error <= count_m + 1e-12, "GUIDE_ENCODER_GEOMETRY_MISMATCH")
    return {"contract": "BSMB-GUIDED-VERTICAL-GEOMETRY-1.0", "status": "PASS",
            "source_manifest_sha256": digest(source / "manifest.json"), "samples_checked": len(rows),
            "anchor_world_m": [0, 0, 0], "attachment_body_local_m": [0, 0, 0],
            "motion_axis_world": [0, 0, 1], "condition": "TAUT_WITH_ATTACHMENT_ON_POSITIVE_VERTICAL_RAY",
            "coordinate": "BAR_COLLAR_Z_RELATIVE_TO_FIRST_ACQUIRED_ENCODER_READING",
            "scope": "IDEAL_CONSTRAINED_APPARATUS_ONLY"}


def verify_execution(root, replica, expected_sha):
    receipt = root / f"execution-{replica}.json"
    require(re.fullmatch(r"[0-9a-f]{64}", expected_sha) and receipt.is_file()
            and digest(receipt) == expected_sha, "PILOT_TRUSTED_EXECUTION_RECEIPT_MISMATCH")
    record = read(receipt)
    require((record["contract"], record["replica"], record["generator_commit"], record["generator_tree"],
             record["config_sha256"], record["base_seed"], record["count"]) ==
            (CONTRACT, replica, COMMIT, TREE, CONFIG_SHA, SEED, COUNT), "PILOT_EXECUTION_IDENTITY_MISMATCH")
    target = root / f"replica-{replica}"
    for path, key in ((target / "run.json", "run_sha256"), (target / "inventory.json", "inventory_sha256"),
                      (root / f"verification-{replica}.json", "verification_sha256")):
        require(digest(path) == record[key], f"PILOT_EXECUTION_ARTIFACT_MISMATCH:{path.name}")
    require(record["cases"] == read(target / "run.json")["cases"], "PILOT_EXECUTION_CASE_MISMATCH")
    return record


def seal(root, out, execution_a, execution_b):
    config = root / "pilot.json"
    require(digest(config) == CONFIG_SHA, "PILOT_CONFIG_DIGEST_MISMATCH")
    executions = [verify_execution(root, name, sha) for name, sha in (("a", execution_a), ("b", execution_b))]
    first, second = executions
    require(first["execution_id"] != second["execution_id"] and first["executables"] == second["executables"]
            and first["launcher_sha256"] == second["launcher_sha256"] and first["runtime"] == second["runtime"],
            "PILOT_EXECUTION_REPLICAS_MISMATCH")
    a, b = root / "replica-a", root / "replica-b"
    namespaces = ("SOURCE", "DIAGNOSTICS", "TRUTH")
    records = inventory(a, namespaces)
    require(len(records) == 29 and records == inventory(b, namespaces) and
            {name: entry["sha256"] for name, entry in records.items()} ==
            read(a / "inventory.json") == read(b / "inventory.json"), "PILOT_REPLAY_MISMATCH")
    report = read(root / "verification-a.json")
    require(report == read(root / "verification-b.json"), "PILOT_REFERENCE_REPLAY_MISMATCH")
    run = read(a / "run.json")
    require(run["seed"] == 524 and run["config"] == read(config) and
            len(run["cases"]) == len(report["cases"]) == len(EXPECTED), "PILOT_IDENTITY_MISMATCH")
    cases = []
    for case, checked, (protocol, sync, geometry) in zip(run["cases"], report["cases"], EXPECTED):
        name = checked["case_id"]
        require(case["case_id"] == name and case["protocol"] == checked["protocol"] == protocol and
                checked["source_integrity"] == "PASS" and checked["synchronization"] == sync and
                checked["model_reference_status"] == "MODEL_REFERENCE_QUALIFIED" and
                checked["geometry"]["status"] == geometry and checked["full_case_status"] ==
                ("FULL_CASE_QUALIFIED" if sync == BOUNDED else "NOT_FULL_CASE_QUALIFIED"),
                "PILOT_DISPOSITION_MISMATCH")
        source = a / "SOURCE" / name
        capture = f"DIAGNOSTICS/{name}/capture_authority.json"
        admission = verify_source(source, read(a / capture), bundle_root=a)
        require(admission == checked["source"] and admission["nominal_rates_hz"] ==
                {"force": 1000, "lpt": 1000}, "PILOT_SOURCE_MISMATCH")
        manifest = read(source / "manifest.json")
        notes = strict_json(manifest["operator_notes"])
        require(notes["generator_contract_id"] == "BSMB-GENERATOR-1.1", "PILOT_GENERATOR_MISMATCH")
        witness = (guide_witness(source, read(a / "TRUTH" / name / "reference.json"), manifest, notes)
                   if protocol == "guided_vertical" else None)
        cases.append({"case_id": name, "protocol": protocol, "source_manifest_sha256": digest(source / "manifest.json"),
            "capture_receipt": capture, "source_profile": [manifest["profile_id"], manifest["profile_version"]],
            "acquisition_profile": notes["acquisition_profile"],
            "native_counts": {"force": case["force_count"], "lpt": case["lpt_count"]},
            "native_timebases": {kind: manifest[f"{kind}_stream"]["timebase"] for kind in ("force", "lpt")},
            "encoder_reference": {"length_m": notes["observed_encoder_zero_m"],
                                  "index": notes["observed_encoder_zero_sample_index"],
                                  "native_time_s": notes["observed_encoder_zero_native_time_s"]},
            "geometry_witness": witness, "verified_source": admission,
            "expected_consumer": {"synchronization": sync, "geometry": "REVIEW_GUIDE_MAPPING" if witness else
                                  "REQUIRES_VERSIONED_CABLE_ANGLE_ADAPTER"},
            "claim_ceilings": notes["claim_ceilings"]})
    out.mkdir(parents=True, exist_ok=False)
    for namespace in ("SOURCE", "DIAGNOSTICS"):
        shutil.copytree(a / namespace, out / namespace)
    public_records = inventory(out, ("SOURCE", "DIAGNOSTICS"))
    require(public_records == {name: entry for name, entry in records.items()
                               if not name.startswith("TRUTH/")}, "CONSUMER_COPY_MISMATCH")
    for case in cases:
        name = case["case_id"]
        require(verify_source(out / "SOURCE" / name, read(out / case["capture_receipt"]), bundle_root=out)
                == case["verified_source"], "CONSUMER_PACKAGE_SOURCE_VERIFICATION_MISMATCH")
    handoff = {"schema_id": "BSMB-RES524-CONSUMER-HANDOFF-1.0",
        "generator_commit": COMMIT, "generator_tree": TREE, "generator_contract": "BSMB-GENERATOR-1.1",
        "execution_contract": CONTRACT,
        "generation_executions": [record["execution_id"] for record in executions],
        "configuration_sha256": CONFIG_SHA, "base_seed": 524, "case_seeds": [524, 525, 526],
        "runtime_dependencies": {"Python": platform.python_version(), "third_party": [],
                                 "platform": platform.platform()},
        "timing_contract": "BSMB-FOUR-EDGE-CAPTURE-1.0", "cases": cases, "files": public_records,
        "deterministic_generated_files": len(records),
        "resource_receipts": [{k: read(replica / "run.json")[k] for k in
                              ("corpus_bytes", "elapsed_s", "peak_rss_bytes", "limits")} for replica in (a, b)],
        "reproduction": [
            "python -m scripts.generate_paired_corpus --config docs/i3/RES524_PILOT_CONFIG.json "
            "--protocol all --count 3 --seed 524 --out FRESH_REPLICA",
            "python -m scripts.verify_paired_corpus --root FRESH_REPLICA --out FRESH_REPORT"],
        "access": "SOURCE_AND_CAPTURE_ONLY; SAME-ACCOUNT FILESYSTEM ACCESS IS NOT ISOLATED"}
    write(out / "handoff.json", handoff)
    write(root / "evaluator-handoff.json", {"schema_id": "BSMB-RES524-EVALUATOR-HANDOFF-1.0",
        "consumer_handoff_sha256": digest(out / "handoff.json"), "files": records,
        "execution_receipts_sha256": {"a": execution_a, "b": execution_b},
        "replica": "replica-a", "verification_report_sha256": digest(root / "verification-a.json"),
        "qualification": [{k: case[k] for k in ("case_id", "model_reference_status", "full_case_status")}
                          for case in report["cases"]], "release": "AFTER_CONSUMER_OUTPUT_SEAL"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--consumer-out", type=Path, required=True)
    parser.add_argument("--execution-a", required=True, help="Trusted digest returned by replica A execution")
    parser.add_argument("--execution-b", required=True, help="Trusted digest returned by replica B execution")
    args = parser.parse_args()
    seal(args.root, args.consumer_out, args.execution_a, args.execution_b)


if __name__ == "__main__":
    main()
