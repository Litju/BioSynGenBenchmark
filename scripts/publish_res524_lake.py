"""Publish the locally verified RES-524 three-case development successor."""

import argparse
from pathlib import Path
import tempfile

from biosyngen_benchmark.paired_source import verify_source
from biosyngen_benchmark.lake import Lake, VERSION, canonical, digest, fingerprint, guarded, require
from scripts.seal_res524_pilot import BOUNDED, EXPECTED, read, verify_execution


def record(kind, **fields):
    return dict(kind=kind, schema_version=VERSION, **fields)


def geometry_witness(case, manifest_sha):
    witness = case["geometry_witness"]
    if case["protocol"] != "guided_vertical":
        require(witness is None, "unexpected constrained-guide witness")
        return None
    expected = {"contract": "BSMB-GUIDED-VERTICAL-GEOMETRY-1.0", "status": "PASS",
                "source_manifest_sha256": manifest_sha, "samples_checked": case["native_counts"]["lpt"],
                "anchor_world_m": [0, 0, 0], "attachment_body_local_m": [0, 0, 0],
                "motion_axis_world": [0, 0, 1], "condition": "TAUT_WITH_ATTACHMENT_ON_POSITIVE_VERTICAL_RAY",
                "coordinate": "BAR_COLLAR_Z_RELATIVE_TO_FIRST_ACQUIRED_ENCODER_READING",
                "scope": "IDEAL_CONSTRAINED_APPARATUS_ONLY"}
    require(canonical(witness) == canonical(expected), "invalid or unbound constrained-guide witness")
    return canonical(witness)


def source_cases(run, authority, digest_a, digest_b):
    first = verify_execution(run, "a", digest_a)
    second = verify_execution(run, "b", digest_b)
    consumer = guarded(run / "consumer")
    handoff = guarded(consumer / "handoff.json")
    require(fingerprint(handoff)[0] == authority, "planar handoff digest mismatch")
    receipt = read(handoff)
    require(receipt["generation_executions"] == [first["execution_id"], second["execution_id"]],
            "planar handoff execution mismatch")
    cases = receipt["cases"]
    require(len(cases) == len(first["cases"]) == len(EXPECTED), "planar case inventory mismatch")
    specs = [(case["protocol"], case["expected_consumer"]["synchronization"]) for case in cases]
    require(specs == [(protocol, sync) for protocol, sync, _ in EXPECTED], "planar case disposition mismatch")
    return first, consumer, receipt


def publish(lake, run, handoff_sha, replica_a, replica_b, version):
    first, consumer, handoff = source_cases(run, handoff_sha, replica_a, replica_b)
    execution_id = first["execution_id"]
    with tempfile.TemporaryDirectory(dir=lake.root / "staging/producer") as folder:
        submissions = []
        package_ids = []
        for case, generated in zip(handoff["cases"], first["cases"], strict=True):
            name = case["case_id"]
            require(name == generated["case_id"], "planar case identity mismatch")
            require(case["source_manifest_sha256"] == generated["source_manifest_sha256"],
                    "planar generated manifest digest mismatch")
            source = guarded(consumer / "SOURCE" / name)
            manifest_sha = fingerprint(source / "manifest.json")[0]
            require(manifest_sha == case["source_manifest_sha256"], "planar SOURCE manifest changed")
            witness = geometry_witness(case, manifest_sha)
            capture_path = f"DIAGNOSTICS/{name}/capture_authority.json"
            capture = guarded(consumer / capture_path)
            require(verify_source(source, read(capture), bundle_root=consumer) == case["verified_source"],
                    "planar SOURCE admission changed")
            view = Path(folder) / name
            artifacts = []
            matched = {path: entry for path, entry in handoff["files"].items()
                       if path.startswith(f"SOURCE/{name}/") or path == capture_path}
            for original, entry in sorted(matched.items()):
                path = original.replace(f"/{name}/", "/", 1)
                target = view / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    found = fingerprint(consumer / original, stream)
                require(found == (entry["sha256"], entry["bytes"]), "planar handoff artifact changed")
                mime = {".csv": "text/csv", ".json": "application/json"}.get(target.suffix, "text/plain")
                artifacts.append(dict(path=path, sha256=found[0], bytes=found[1], media_type=mime,
                                      role="capture" if original == capture_path else "native-source"))
            if witness is not None:
                path = "DIAGNOSTICS/geometry_witness.json"
                with (view / path).open("xb") as stream:
                    stream.write(witness)
                artifacts.append(dict(path=path, sha256=digest(witness), bytes=len(witness),
                                      media_type="application/json", role="geometry-witness"))
                artifacts.sort(key=lambda item: item["path"])
            acquisition_id = f"{execution_id}-{name}"
            model = dict(protocol=generated["protocol"], parameters=generated["parameters"],
                         producer_tree=first["generator_tree"])
            acquisition = {key: case[key] for key in ("source_profile", "acquisition_profile", "native_timebases")}
            provenance = record(
                "GenerationReceipt", execution_id=execution_id, world_id=f"world-{execution_id}-{name}",
                acquisition_id=acquisition_id, acquisition_specification=digest(canonical(acquisition)),
                model_and_parameters=digest(canonical(model)), producer_commit=first["generator_commit"],
                producer_tree=first["generator_tree"], executable=digest(canonical(first["executables"])),
                dependency_inventory=digest(canonical(first["runtime"])), configuration=first["config_sha256"],
                source_inventory=digest(canonical(artifacts)),
            )
            provenance_sha = digest(canonical(provenance))
            sync = case["expected_consumer"]["synchronization"]
            profile, profile_version = case["source_profile"]
            if not profile.endswith(f"-{profile_version}"):
                profile = f"{profile}-{profile_version}"
            package = record("SourcePackageManifest", acquisition_id=acquisition_id,
                             profile=profile, generation_receipt=provenance_sha,
                             disposition="DEVELOPMENT_BOUNDED_CAPTURE" if sync == BOUNDED else sync,
                             artifacts=artifacts)
            package_ids.append(digest(canonical(package)))
            submissions.append((view, package, provenance, provenance_sha))
        dataset = record("DatasetManifest", dataset_id="res524-planar-development", version=version,
                         packages=package_ids)
        return dict(dataset=dataset, dataset_sha256=lake.publish_source(dataset, submissions),
                    planar_handoff_sha256=handoff_sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-root", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--handoff", required=True)
    parser.add_argument("--execution-a", required=True)
    parser.add_argument("--execution-b", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    result = publish(Lake(args.lake_root), args.run, args.handoff, args.execution_a, args.execution_b, args.version)
    print(canonical(result).decode("ascii"), end="")


if __name__ == "__main__":
    main()
