"""Replay the spatial fixture in fresh processes and publish only summaries."""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys

from biosyngen_benchmark.lake import canonical, digest as digest_bytes, is_hex
from biosyngen_benchmark.paired_source import digest
from scripts.res840_observation_contract import checkout_source, require_observation_dispositions, require_revision


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    receipts = []
    for name in ("a", "b"):
        replica, report = root / name, root / f"verification-{name}.json"
        subprocess.run([sys.executable, "-m", "scripts.export_spatial_hold_observations",
                        "--out", str(replica)], check=True)
        subprocess.run([sys.executable, "-m", "scripts.verify_spatial_hold_observations",
                        "--root", str(replica), "--out", str(report)], check=True)
        receipts.append(({p.relative_to(replica).as_posix(): digest(p) for p in replica.rglob("*") if p.is_file()},
                         json.loads(report.read_text(encoding="utf-8"))))
    if receipts[0] != receipts[1]:
        raise ValueError("SPATIAL_FRESH_REPLAY_MISMATCH")
    source = json.loads((root / "a/run.json").read_text(encoding="utf-8"))["source"]
    seal(root / "summary.json", {"source": source, "platform": platform.system(),
                                 "replayed_files": len(receipts[0][0]), "cases": receipts[0][1],
                                 "inventory_sha256": digest_bytes(canonical(receipts[0][0]))})


def compare(summaries, expected_source):
    if len(summaries) != 2 or {doc["platform"] for doc in summaries} != {"Windows", "Linux"}:
        raise ValueError("EXPECTED_WINDOWS_AND_LINUX")
    a, b = summaries
    require_revision(expected_source)
    if a["source"] != expected_source or b["source"] != expected_source or any(
            report["replayed_files"] != 37 or not is_hex(report.get("inventory_sha256"), 64)
            for report in summaries):
        raise ValueError("SPATIAL_PLATFORM_REPLAY_OR_PROVENANCE_MISMATCH")
    delta = {}
    require_observation_dispositions(a["cases"])
    require_observation_dispositions(b["cases"])
    by_name = {row["case"]: row for row in b["cases"]}
    for left in a["cases"]:
        right = by_name[left["case"]]
        if {k: v for k, v in left.items() if k != "plate_impulses_N_s"} != {
                k: v for k, v in right.items() if k != "plate_impulses_N_s"}:
            raise ValueError(f"SPATIAL_PLATFORM_DISPOSITION_MISMATCH:{left['case']}")
        delta[left["case"]] = [abs(u - v) for u, v in
                               zip(left["plate_impulses_N_s"], right["plate_impulses_N_s"], strict=True)]
    return {"status": "PLATFORM_DISPOSITIONS_MATCH", "source": a["source"],
            "case_count": len(delta), "fresh_replay_files_per_platform": a["replayed_files"],
            "informational_plate_impulse_differences_N_s": delta}


def seal(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    if (args.run is None) == (args.compare is None):
        parser.error("choose one of --run and --compare")
    if args.run is not None:
        run(args.run)
    else:
        summaries = [json.loads(path.read_text(encoding="utf-8"))
                     for path in sorted(args.compare.glob("*/summary.json"))]
        outcome = compare(summaries, checkout_source())
        seal(args.compare / "comparison.json", outcome)
        print(json.dumps(outcome))


if __name__ == "__main__":
    main()
