"""Validate externally produced result bundles against finalized SOURCE."""

from biosyngen_benchmark.lake import canonical, digest, fingerprint, guarded, require, validate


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
