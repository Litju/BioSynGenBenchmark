"""Run RES-908 v2 Phase A (observation domain, no protected reference) and write results-v2/phase-a-v2.json.

Usage (from the worktree root):
    <venv python> -m evaluation.res908.run_phase_a_v2
"""

import json
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2

HERE = Path(__file__).resolve().parent
OUT = HERE / "results-v2" / "phase-a-v2.json"


def main():
    spec, file_sha = E2.load_spec_v2()
    sample_counts = {}
    attempts = {}
    for case in spec["cases"]:
        force = E.load_source_csv(E2.LAKE_ROOT_DEFAULT, case["source_streams"]["force"]) \
            if "force" in case["source_streams"] else None
        sample_counts[case["case_key"]] = len(force["time_s"]) if force else 0
        attempts[case["case_key"]] = case["consumer_attempt_id"]
    adapter = E2.ConsumerAdapterV2(attempts, sample_counts)
    result = E2.run_observation_domain_v2(spec, E2.LAKE_ROOT_DEFAULT, adapter)
    result["spec_file_sha256"] = file_sha
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(E.canonical_bytes(result))
    summary = {}
    for case_key, rows in result.get("cases", {}).items():
        summary[case_key] = {r["quantity"]: r["status"] for r in rows}
    print(json.dumps({"admission": result["admission"], "summary": summary}, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
