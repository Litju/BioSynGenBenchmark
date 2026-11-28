"""Validate and publish externally produced result bundles and evaluations."""

from pathlib import Path
import tempfile

from biosyngen_benchmark.lake import (
    VERSION, canonical, digest, fingerprint, guarded, read_record, require, segments, validate,
)


def verify_result(lake, dataset_id, version, root, bundle, specification, attempt):
    validate(bundle, "ResultBundleManifest")
    validate(specification, "AnalysisSpecification")
    validate(attempt, "AnalysisAttemptReceipt")
    dataset = lake.get_dataset(dataset_id, version)
    require(bundle["dataset_manifest"] == digest(canonical(dataset)), "result dataset binding mismatch")
    package = lake.get_package(dataset_id, version, bundle["package"])
    require(bundle["acquisition_id"] == package["acquisition_id"], "result acquisition binding mismatch")
    require(specification["package"] == bundle["package"]
            and attempt["analysis_specification"] == digest(canonical(specification))
            and bundle["attempt"] == digest(canonical(attempt)), "result analysis binding mismatch")
    source = {item["sha256"] for item in package["artifacts"]}
    require(set(bundle["consumed"]) <= source, "result consumed source outside package")
    artifacts = {item["path"]: item for item in bundle["artifacts"]}
    declared = {item["sha256"] for item in artifacts.values()}
    require({attempt["import_receipt"], attempt["native_receipt"], attempt["reopen_receipt"]} <= declared,
            "result execution receipts missing from artifact inventory")
    root = guarded(root)
    folders = [root]
    observed = {}
    while folders:
        for path in folders.pop().iterdir():
            path = guarded(path)
            if path.is_dir():
                folders.append(path)
            else:
                relative = path.relative_to(root).as_posix()
                require(relative in artifacts, f"unexpected result artifact: {relative}")
                observed[relative] = fingerprint(path)
    require(observed == {path: (item["sha256"], item["bytes"]) for path, item in artifacts.items()},
            "result artifact inventory mismatch")
    return {"result_bundle_sha256": digest(canonical(bundle)), "artifact_count": len(artifacts),
            "status": "VERIFIED_RESULT_CUSTODY"}


def final_path(lake, zone, identity):
    require(len(segments(identity)) == 1 and identity == identity.lower(), "invalid publication identity")
    return lake.root / zone / f"{identity}.json"


def finalize(lake, stage, zone, identity, manifest):
    receipt = dict(kind="PublicationReceipt", schema_version=VERSION, publication_id=identity,
                   manifest=manifest, zone=zone.replace("/", "-"))
    validate(receipt, "PublicationReceipt")
    lake._write(stage / "publication", final_path(lake, zone, identity), canonical(receipt))
    return receipt


def publish_result(lake, dataset_id, version, root, bundle, specification, attempt):
    """Install result objects and finalize the immutable attempt identity last."""
    verified = verify_result(lake, dataset_id, version, root, bundle, specification, attempt)
    zone, identity = "results/plate2bar", attempt["attempt_id"]
    final_path(lake, zone, identity)
    root = guarded(root)
    with tempfile.TemporaryDirectory(dir=guarded(lake.root / "staging/consumer")) as directory:
        stage = Path(directory)
        for index, item in enumerate(bundle["artifacts"]):
            lake._install_artifact(stage / str(index), root / item["path"], item, "results")
        for key, record in (("bundle", bundle), ("attempt", attempt), ("specification", specification)):
            data = canonical(record)
            lake._write(stage / key, lake._zone_object("results", digest(data)), data)
        return finalize(lake, stage, zone, identity, verified["result_bundle_sha256"])


def read_published_result(lake, identity):
    zone = "results/plate2bar"
    receipt = read_record(final_path(lake, zone, identity), "PublicationReceipt")
    require(receipt["publication_id"] == identity and receipt["zone"] == "results-plate2bar",
            "result publication receipt mismatch")

    def read(sha, kind):
        record = read_record(lake._zone_object("results", sha), kind)
        require(digest(canonical(record)) == sha, "result record identity mismatch")
        return record

    bundle = read(receipt["manifest"], "ResultBundleManifest")
    attempt = read(bundle["attempt"], "AnalysisAttemptReceipt")
    specification = read(attempt["analysis_specification"], "AnalysisSpecification")
    require(attempt["attempt_id"] == identity and specification["package"] == bundle["package"],
            "result attempt identity mismatch")
    for item in bundle["artifacts"]:
        require(fingerprint(lake._zone_object("results", item["sha256"])) == (item["sha256"], item["bytes"]),
                "result object identity mismatch")
    return bundle


def publish_evaluation(lake, result_id, evaluation, specification, outcomes):
    """Finalize evaluator output in the protected zone after checking its parents."""
    validate(evaluation, "EvaluationReceipt")
    identity = evaluation["execution_id"]
    zone = "evaluations/protected"
    final_path(lake, zone, identity)
    bundle = read_published_result(lake, result_id)
    require(digest(canonical(bundle)) == evaluation["result_bundle"], "evaluation result binding mismatch")
    reference_sha = evaluation["protected_reference"]
    require(fingerprint(lake._zone_object("protected", reference_sha))[0] == reference_sha,
            "evaluation protected reference mismatch")
    with tempfile.TemporaryDirectory(dir=guarded(lake.root / "staging/evaluator")) as directory:
        stage = Path(directory)
        for key, path in (("specification", specification), ("outcomes", outcomes)):
            sha, size = fingerprint(path)
            require(sha == evaluation[key], f"evaluation {key} binding mismatch")
            item = dict(path=key, sha256=sha, bytes=size)
            lake._install_artifact(stage / key, path, item, "protected")
        data = canonical(evaluation)
        sha = digest(data)
        lake._write(stage / "evaluation", lake._zone_object("protected", sha), data)
        return finalize(lake, stage, zone, identity, sha)
