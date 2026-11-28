"""Publish qualified RES-840 SOURCE and capture diagnostics to a local lake."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from biosyngen_benchmark.lake import Lake, VERSION, canonical, digest, fingerprint, guarded, require
from scripts.res840_observation_contract import CASES, require_observation_dispositions, require_revision


def read(path):
    with guarded(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def record(kind, **fields):
    return dict(kind=kind, schema_version=VERSION, **fields)


def replica_inventory(root):
    inventory = {}
    folders = [guarded(root)]
    while folders:
        for path in folders.pop().iterdir():
            path = guarded(path)
            if path.is_dir():
                folders.append(path)
            else:
                sha, size = fingerprint(path)
                inventory[path.relative_to(root).as_posix()] = {"sha256": sha, "bytes": size}
    return inventory


def verify_spatial_source(root, name):
    from scripts.verify_spatial_hold_observations import verify_source
    return verify_source(root, name)


def executable_digest(commit):
    source = subprocess.check_output(["git", "show", f"{commit}:scripts/export_spatial_hold_observations.py"])
    return hashlib.sha256(source).hexdigest()


def revision_tree(commit):
    return subprocess.check_output(["git", "rev-parse", f"{commit}^{{tree}}"], text=True).strip()


def publish(lake, run, summary_sha256, version):
    run = guarded(run)
    summary_path = guarded(run / "summary.json")
    require(fingerprint(summary_path)[0] == summary_sha256, "SPATIAL_TRUSTED_SUMMARY_DIGEST_MISMATCH")
    summary = read(summary_path)
    source_revision = summary["source"]
    require_revision(source_revision)
    require(revision_tree(source_revision["commit"]) == source_revision["tree"],
            "SPATIAL_SOURCE_TREE_MISMATCH")
    require(summary["platform"] in ("Windows", "Linux") and summary["replayed_files"] == 37,
            "SPATIAL_FRESH_REPLAY_SUMMARY_INVALID")
    cases = summary["cases"]
    require_observation_dispositions(cases)
    a, b = guarded(run / "a"), guarded(run / "b")
    files_a, files_b = replica_inventory(a), replica_inventory(b)
    require(len(files_a) == len(files_b) == 37 and files_a == files_b,
            "SPATIAL_REPLICA_INVENTORY_MISMATCH")
    replay_inventory_sha = digest(canonical({path: item["sha256"] for path, item in files_a.items()}))
    require(summary["inventory_sha256"] == replay_inventory_sha,
            "SPATIAL_TRUSTED_REPLAY_INVENTORY_MISMATCH")
    run_a, run_b = read(a / "run.json"), read(b / "run.json")
    require(run_a["source"] == run_b["source"] == source_revision,
            "SPATIAL_EXACT_SOURCE_REVISION_MISMATCH")
    require(run_a["cases"] == run_b["cases"],
            "SPATIAL_REPLICA_CASE_MISMATCH")
    generated = {row["case"]: row for row in run_a["cases"]}
    require(len(generated) == len(run_a["cases"]) == len(CASES) and set(generated) == set(CASES),
            "SPATIAL_GENERATED_CASE_INVENTORY_MISMATCH")
    executable = executable_digest(source_revision["commit"])

    with tempfile.TemporaryDirectory(dir=lake.root / "staging/producer") as staging:
        submissions, package_ids = [], []
        for checked in cases:
            name = checked["case"]
            source = guarded(a / "SOURCE" / name)
            diagnostic = guarded(a / "DIAGNOSTICS" / name)
            manifest_sha = fingerprint(source / "manifest.json")[0]
            require(generated[name]["source_manifest_sha256"] == manifest_sha
                    and generated[name]["mechanics"] == checked["mechanics"],
                    "SPATIAL_GENERATED_CASE_BINDING_FAILED")
            _, manifest, _, _, _ = verify_spatial_source(a, name)
            require(manifest["profile_id"] == "BSMB-SPATIAL-HOLD-FORCE-LPT-1.0"
                    and manifest["case_id"] == name
                    and manifest["world"]["commit"] == source_revision["commit"]
                    and manifest["world"]["tree"] == source_revision["tree"],
                    "SPATIAL_SOURCE_CUSTODY_FAILED")
            require({path.name for path in diagnostic.iterdir()} == {"capture_authority.json"},
                    "SPATIAL_DIAGNOSTICS_INVENTORY_INVALID")
            capture = guarded(diagnostic / "capture_authority.json")
            artifacts, view = [], Path(staging) / name
            for base, prefix in ((source, f"SOURCE/{name}/"), (diagnostic, f"DIAGNOSTICS/{name}/")):
                for path in sorted(p for p in base.rglob("*") if p.is_file()):
                    rel = path.relative_to(base).as_posix()
                    target_rel = ("SOURCE/" if base == source else "DIAGNOSTICS/") + rel
                    target = view / target_rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as output:
                        found = fingerprint(path, output)
                    expected = files_a[f"{prefix}{rel}"]
                    require(found == (expected["sha256"], expected["bytes"]),
                            "SPATIAL_TRUSTED_ARTIFACT_CHANGED")
                    media_type = {".json": "application/json", ".csv": "text/csv"}.get(path.suffix, "text/plain")
                    artifacts.append(dict(path=target_rel, sha256=found[0], bytes=found[1],
                                          media_type=media_type,
                                          role="capture" if path == capture else "native-source"))
            artifacts.sort(key=lambda item: item["path"])
            case_binding = {"summary_sha256": summary_sha256, "case": checked,
                            "source_manifest_sha256": manifest_sha,
                            "capture_sha256": files_a[f"DIAGNOSTICS/{name}/capture_authority.json"]["sha256"]}
            provenance = record("GenerationReceipt", execution_id=f"res840-{summary_sha256[:24]}",
                world_id=f"world-res840-{source_revision['tree'][:12]}-{name}",
                acquisition_id=f"res840-{name}-{manifest_sha[:16]}",
                acquisition_specification=digest(canonical(case_binding)),
                model_and_parameters=digest(canonical({key: manifest["world"][key] for key in
                    ("model_id", "model_version", "mjcf_sha256", "timestep_s", "integrator", "solver", "cone",
                     "solver_tolerance")})),
                producer_commit=source_revision["commit"], producer_tree=source_revision["tree"],
                executable=executable,
                dependency_inventory=digest(canonical({key: manifest["world"][key] for key in
                    ("mujoco", "numpy", "scipy")})),
                configuration=summary_sha256, source_inventory=digest(canonical(artifacts)))
            receipt_sha = digest(canonical(provenance))
            package = record("SourcePackageManifest", acquisition_id=provenance["acquisition_id"],
                profile=manifest["profile_id"],
                generation_receipt=receipt_sha,
                disposition=checked["mechanics"],
                artifacts=artifacts)
            package_ids.append(digest(canonical(package)))
            submissions.append((view, package, provenance, receipt_sha))
        dataset = record("DatasetManifest", dataset_id="res840-spatial-hold", version=version,
                         packages=package_ids)
        return dict(dataset=dataset, dataset_sha256=lake.publish_source(dataset, submissions),
                    replay_summary_sha256=summary_sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-root", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--summary-sha256", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    print(canonical(publish(Lake(args.lake_root), args.run, args.summary_sha256, args.version)).decode("ascii"), end="")


if __name__ == "__main__":
    main()
