"""Publish the locally verified RES-524 three-case development successor."""

import argparse
from pathlib import Path
import tempfile

from biosyngen_benchmark.paired_source import verify_source
from biosyngen_benchmark.lake import Lake, VERSION, canonical, digest, fingerprint, guarded, require
from scripts.execute_res524_pilot import SLACK
from scripts.seal_res524_pilot import BOUNDED, EXPECTED, inventory, read, verify_execution

SLACK_REFUSAL = "NOT_EVALUABLE_SLACK_CABLE_REFUSED"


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
    result = publish_cases(lake, first, consumer, handoff, "res524-planar-development", version)
    return dict(result, planar_handoff_sha256=handoff_sha)


def require_slack_disposition(checked, generated):
    require(checked["case_id"] == generated["case_id"]
            and checked["protocol"] == generated["protocol"] == "deadlift"
            and checked["source_integrity"] == "PASS"
            and checked["model_reference_status"] == "MODEL_REFERENCE_QUALIFIED"
            and checked["synchronization"] == BOUNDED
            and checked["full_case_status"] == "NOT_FULL_CASE_QUALIFIED"
            and checked["geometry"]["status"] == SLACK_REFUSAL
            and checked["geometry"]["refusal"] == "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED",
            "slack control disposition mismatch")


def publish_slack(lake, run, replica_a, replica_b, version):
    first = verify_execution(run, "a", replica_a, SLACK)
    second = verify_execution(run, "b", replica_b, SLACK)
    require(first["execution_id"] != second["execution_id"] and all(first[key] == second[key] for key in
            ("runtime", "executables", "launcher_sha256", "inventory_sha256", "verification_sha256")),
            "slack control execution mismatch")
    a, b = guarded(run / "replica-a"), guarded(run / "replica-b")
    namespaces = ("SOURCE", "DIAGNOSTICS", "TRUTH")
    files = inventory(a, namespaces)
    require(files == inventory(b, namespaces) and {name: item["sha256"] for name, item in files.items()}
            == read(a / "inventory.json"), "slack control replay mismatch")
    checked, = read(run / "verification-a.json")["cases"]
    generated, = first["cases"]
    require_slack_disposition(checked, generated)
    name = checked["case_id"]
    manifest = read(a / "SOURCE" / name / "manifest.json")
    case = dict(
        case_id=name, protocol="deadlift", geometry_witness=None, source_manifest_sha256=generated["source_manifest_sha256"],
        verified_source=checked["source"], source_profile=[manifest["profile_id"], manifest["profile_version"]],
        native_timebases={key: manifest[f"{key}_stream"]["timebase"] for key in ("force", "lpt")},
        acquisition_profile=read(a / "run.json")["config"], expected_consumer={"synchronization": BOUNDED},
        disposition=SLACK_REFUSAL,
    )
    return publish_cases(lake, first, a, {"cases": [case], "files": files}, "res524-slack-negative", version)


def publish_cases(lake, first, consumer, handoff, dataset_id, version):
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
            evidence_path = "DIAGNOSTICS/geometry_witness.json"
            evidence_role = "geometry-witness"
            if case.get("disposition") == SLACK_REFUSAL:
                witness = canonical({"source_manifest_sha256": manifest_sha, "status": SLACK_REFUSAL,
                                     "refusal": "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"})
                evidence_path = "DIAGNOSTICS/slack_refusal.json"
                evidence_role = "slack-refusal"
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
                with (view / evidence_path).open("xb") as stream:
                    stream.write(witness)
                artifacts.append(dict(path=evidence_path, sha256=digest(witness), bytes=len(witness),
                                      media_type="application/json", role=evidence_role))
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
                             disposition=case.get("disposition", "DEVELOPMENT_BOUNDED_CAPTURE" if sync == BOUNDED else sync),
                             artifacts=artifacts)
            package_ids.append(digest(canonical(package)))
            submissions.append((view, package, provenance, provenance_sha))
        dataset = record("DatasetManifest", dataset_id=dataset_id, version=version,
                         packages=package_ids)
        return dict(dataset=dataset, dataset_sha256=lake.publish_source(dataset, submissions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-root", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    authorization = parser.add_mutually_exclusive_group(required=True)
    authorization.add_argument("--handoff")
    authorization.add_argument("--slack", action="store_true")
    parser.add_argument("--execution-a", required=True)
    parser.add_argument("--execution-b", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    lake = Lake(args.lake_root)
    if args.slack:
        result = publish_slack(lake, args.run, args.execution_a, args.execution_b, args.version)
    else:
        result = publish(lake, args.run, args.handoff, args.execution_a, args.execution_b, args.version)
    print(canonical(result).decode("ascii"), end="")


if __name__ == "__main__":
    main()
