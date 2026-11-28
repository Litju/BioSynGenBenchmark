"""Execute the frozen RES-524 generator and verifier from their pinned Git bytes."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import uuid
import zipfile

from biosyngen_benchmark.paired_source import digest, require, strict_json

COMMIT = "9732c84e1737e5e52ec436799a31c439324770e0"
TREE = "16f4b8b62ccbc8da63d0ef7dbfce88a81ea90662"
CONFIG_SHA = "283adf4d642edaf4c46536513f011863be4e3b24180468f731d264b3fcaf5746"
CONTRACT = "BSMB-RES524-LOCAL-EXECUTION-1.0"
MODULE_ROOTS = ("biosyngen", "biosyngen_benchmark", "scripts")
SEED = 524
COUNT = 3
SLACK = ("BSMB-RES524-SLACK-EXECUTION-1.0", "bde05520dbe77bd966e4c2af46f57c855105fc76572466a58f7f73ec70ead4f7",
         525, 1)
PILOT = (CONTRACT, CONFIG_SHA, SEED, COUNT)
BOOTSTRAP = (
    "import os, runpy, sys; sys.path.insert(0, os.getcwd()); "
    "module = sys.argv.pop(1); runpy.run_module(module, run_name='__main__', alter_sys=True)"
)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def generate(repo, root, replica, slack=False):
    contract, configuration, seed, count = SLACK if slack else PILOT
    root = root.resolve(strict=True)
    config = root / "pilot.json"
    require(digest(config) == configuration, "PILOT_CONFIG_DIGEST_MISMATCH")
    actual_commit = git(repo, "rev-parse", "--verify", f"{COMMIT}^{{commit}}")
    actual_tree = git(repo, "rev-parse", "--verify", f"{actual_commit}^{{tree}}")
    require((actual_commit, actual_tree) == (COMMIT, TREE), "PILOT_EXECUTABLE_GIT_IDENTITY_MISMATCH")
    target, report = root / f"replica-{replica}", root / f"verification-{replica}.json"
    receipt = root / f"execution-{replica}.json"
    require(not any(p.exists() for p in (target, report, receipt)), "PILOT_RUN_TARGET_ALREADY_EXISTS")
    execution_id = uuid.uuid4().hex
    work = root / f"execution-{replica}-{execution_id}"
    work.mkdir()
    archive, code = work / "producer.zip", work / "producer"
    subprocess.run(["git", "-C", str(repo), "archive", "--format=zip", f"--output={archive}", actual_commit,
                    *MODULE_ROOTS], check=True)
    with zipfile.ZipFile(archive) as entries:
        entries.extractall(code)
    executable_inventory = {
        p.relative_to(code).as_posix(): digest(p) for p in sorted(code.rglob("*")) if p.is_file()
    }
    recorded_config = work / "pilot.json"
    with recorded_config.open("xb") as stream:
        stream.write(config.read_bytes())
    require(digest(recorded_config) == configuration, "PILOT_CONFIG_DIGEST_MISMATCH")
    launcher = [sys.executable, "-I", "-B", "-c", BOOTSTRAP]
    subprocess.run([*launcher, "scripts.generate_paired_corpus", "--config", str(recorded_config),
                    "--protocol", "deadlift" if slack else "all", "--count", str(count), "--seed", str(seed),
                    "--out", str(target)],
                   cwd=code, check=True, stdout=sys.stderr)
    subprocess.run([*launcher, "scripts.verify_paired_corpus", "--root", str(target), "--out", str(report)],
                   cwd=code, check=True, stdout=sys.stderr)
    run = strict_json((target / "run.json").read_text(encoding="utf-8"))
    record = {
        "contract": contract, "execution_id": execution_id, "replica": replica,
        "generator_commit": actual_commit, "generator_tree": actual_tree,
        "archive_sha256": digest(archive), "executables": executable_inventory,
        "launcher_sha256": hashlib.sha256(BOOTSTRAP.encode("ascii")).hexdigest(),
        "config_sha256": digest(recorded_config), "base_seed": seed, "count": count,
        "runtime": {"python": sys.version, "python_executable_sha256": digest(Path(sys.executable)),
                    "platform": platform.platform(), "third_party": []},
        "run_sha256": digest(target / "run.json"), "inventory_sha256": digest(target / "inventory.json"),
        "verification_sha256": digest(report), "cases": run["cases"],
    }
    with receipt.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(record, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    return digest(receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--replica", choices=("a", "b"), required=True)
    parser.add_argument("--slack", action="store_true")
    args = parser.parse_args()
    print(generate(Path(__file__).resolve().parents[1], args.root, args.replica, args.slack))


if __name__ == "__main__":
    main()
