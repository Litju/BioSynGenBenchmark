"""Trusted reference-steward registration of pinned producer TRUTH into the lake protected zone.

The steward copies the exact bytes of producer TRUTH files whose producer chain verifies.
It never regenerates, modifies or re-derives a reference. Protected bytes are written only
under the protected zone. Objects are content-addressed and append-only; the catalog and index
are written after the objects they name, so a reader sees either a complete reference or none.
Command output reports identifiers, paths, roles, byte counts and digests only.
"""

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess

from biosyngen_benchmark.lake import (
    Lake, VERSION, canonical, digest, fingerprint, guarded, install, is_hex, read_record, require, segments,
)

CATALOG_KIND = "ProtectedReferenceCatalog"
INDEX_KIND = "ProtectedReferenceIndex"
CATALOG_FIELDS = {"kind", "schema_version", "package_id", "dataset", "case_id", "acquisition_id",
                  "producer_revision", "producer_run", "source_manifest_sha256",
                  "generation_receipt_sha256", "files"}
AUTHORITY_FIELD = "producer_revision_authority"
FILE_FIELDS = {"role", "original_relative_path", "sha256", "bytes", "media_type"}
RES840_RECEIPTS = {"generation_receipt", "replay_summary", "verification_a", "verification_b"}
RES524_RECEIPTS = {"generation_receipt", "execution_a", "execution_b", "verification_a", "verification_b"}
REPO = Path(__file__).resolve().parents[1]
PRODUCER_ROOT = Path("E:/Data/Projects/BioSynGenBenchmark")
SLACK_REFUSAL = "NOT_EVALUABLE_SLACK_CABLE_REFUSED"

# Reference roles for each file kind. RES-840 cases hold a gzip reference and its checksum listing.
# RES-524 cases hold a flat, sealed TRUTH inventory (checksums.sha256 lists every other file).
TRUTH_840 = {"reference.json.gz": ("truth-reference", "application/gzip"),
             "checksums.sha256": ("truth-checksums", "text/plain")}
TRUTH_524 = {"checksums.sha256": ("truth-checksums", "text/plain"),
             "reference.json": ("truth-reference", "application/json"),
             "support_intervals.csv": ("truth-support-intervals", "text/csv"),
             "context_qualification.json": ("truth-context-qualification", "application/json"),
             "mechanics_submission.json": ("truth-mechanics-submission", "application/json"),
             "model_events.json": ("truth-model-events", "application/json")}

RES524_REVISION = "9732c84e1737e5e52ec436799a31c439324770e0"
FROZEN_PRODUCER = "8c18d818d580cae81ce7104c52a0e4110fe64401"
RES524_AUTHORITY = ("design-authority-v1 section 0: original planar execution 9732c84 "
                    "(ancestor of frozen producer 8c18d818)")
RES840_REVISION = "2553b36f38bad7307d429d58950b7c6ee61a3afc"
RES840_SUMMARY = "039e5c13346f3b99f6759e1a8ac8019162e8281ae0a7346c99995065a4f33368"

PLANAR_RUN = "runs/i3/res524/working/lake-successor-20261128"
SLACK_RUN = "runs/i3/res524/working/slack-successor-20261128"
RES840_RUN = "runs/i3/res840/working/lake-2553b36-20261128"

REGISTRY = {
    "827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98": dict(
        family="res524", kind="planar", dataset=("res524-planar-development", "3"),
        case="trial-00000524-0000", run=PLANAR_RUN, revision=RES524_REVISION, authority=RES524_AUTHORITY),
    "9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b": dict(
        family="res524", kind="planar", dataset=("res524-planar-development", "3"),
        case="trial-00000524-0002", run=PLANAR_RUN, revision=RES524_REVISION, authority=RES524_AUTHORITY),
    "bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4": dict(
        family="res524", kind="planar", dataset=("res524-planar-development", "3"),
        case="trial-00000524-0001", run=PLANAR_RUN, revision=RES524_REVISION, authority=RES524_AUTHORITY),
    "bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6": dict(
        family="res524", kind="slack", dataset=("res524-slack-negative", "2"),
        case="trial-00000525-0000", run=SLACK_RUN, revision=RES524_REVISION, authority=RES524_AUTHORITY),
    "ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="nominal_0p3s_red_window",
        run=RES840_RUN, revision=RES840_REVISION, summary=RES840_SUMMARY),
    "bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="bar_push_40N_50ms",
        run=RES840_RUN, revision=RES840_REVISION, summary=RES840_SUMMARY),
    "19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="pelvis_push_60N_100ms",
        run=RES840_RUN, revision=RES840_REVISION, summary=RES840_SUMMARY),
    "02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="finger_release_at_1s",
        run=RES840_RUN, revision=RES840_REVISION, summary=RES840_SUMMARY),
}


def read_bytes(path):
    with guarded(path).open("rb") as stream:
        return stream.read()


def regular_file(path):
    """A regular file with exactly one name; symlinks, reparse points and hard links are refused."""
    path = guarded(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"regular unlinked file required: {path.name}")
    return path


def read_json(path):
    return json.loads(read_bytes(regular_file(path)))


def file_digest(path):
    return fingerprint(regular_file(path))


@lru_cache(maxsize=None)
def git_tree(revision):
    return subprocess.check_output(["git", "-C", str(REPO), "rev-parse", f"{revision}^{{tree}}"],
                                   text=True).strip()


def git_is_ancestor(ancestor, descendant):
    return subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", ancestor, descendant],
                          check=False).returncode == 0


@lru_cache(maxsize=None)
def replica_inventory(root):
    """Map of every file under a replica root to its digest and size. Links are refused."""
    root = guarded(root)
    inventory = {}
    folders = [root]
    while folders:
        for path in folders.pop().iterdir():
            path = guarded(path)
            if path.is_dir():
                folders.append(path)
            else:
                sha, size = fingerprint(regular_file(path))
                inventory[path.relative_to(root).as_posix()] = {"sha256": sha, "bytes": size}
    return inventory


def namespace_inventory(root, names):
    """Files under the named top-level namespaces only, as {relative path: digest and size}."""
    inventory = {}
    for name in names:
        folders = [guarded(root / name)]
        while folders:
            for path in folders.pop().iterdir():
                path = guarded(path)
                if path.is_dir():
                    folders.append(path)
                else:
                    sha, size = fingerprint(regular_file(path))
                    inventory[path.relative_to(root).as_posix()] = {"sha256": sha, "bytes": size}
    return inventory


def files_under(folder):
    """Relative posix paths of every regular file under a folder, with links refused."""
    folder = guarded(folder)
    found = []
    folders = [folder]
    while folders:
        for path in folders.pop().iterdir():
            path = guarded(path)
            if path.is_dir():
                folders.append(path)
            else:
                regular_file(path)
                found.append(path.relative_to(folder).as_posix())
    return sorted(found)


def truth_listing(truth, roles):
    """Flat, closed TRUTH directory sealed by checksums.sha256 (lines: '<sha>  <name>').

    Returns {name: (role, media_type, sha256, bytes)} for every file, including the checksum listing.
    """
    truth = guarded(truth)
    actual = {path.name for path in truth.iterdir()}
    require(all(not guarded(truth / name).is_dir() for name in actual), "TRUTH_DIRECTORY_UNEXPECTED")
    listing = read_bytes(regular_file(truth / "checksums.sha256")).decode("ascii")
    sealed = {}
    for line in listing.splitlines():
        value, separator, name = line.partition("  ")
        require(separator and is_hex(value, 64) and name not in sealed and name != "checksums.sha256"
                and name in roles, "TRUTH_CHECKSUM_LINE_REFUSED")
        sealed[name] = value
    require(actual == set(sealed) | {"checksums.sha256"}, "TRUTH_INVENTORY_MISMATCH")
    require(listing == "".join(f"{sealed[name]}  {name}\n" for name in sorted(sealed)), "TRUTH_LISTING_NOT_CANONICAL")
    result = {}
    for name in sorted(actual):
        role, media_type = roles[name] if name in roles else ("truth-checksums", "text/plain")
        sha, size = file_digest(truth / name)
        if name != "checksums.sha256":
            require(sha == sealed[name], f"TRUTH_CHECKSUM_MISMATCH: {name}")
        result[name] = (role, media_type, sha, size)
    return result


def replica_path(replica, case, artifact_path):
    zone, rest = artifact_path.split("/", 1)
    require(zone in ("SOURCE", "DIAGNOSTICS"), f"unexpected package artifact zone: {artifact_path}")
    return replica / zone / case / rest


def chain_res840(lake, package_id, package, receipt_sha, receipt, entry, producer_root):
    run = guarded(producer_root / entry["run"])
    summary_path = regular_file(run / "summary.json")
    summary_sha = fingerprint(summary_path)[0]
    require(summary_sha == entry["summary"] == receipt["configuration"], "SUMMARY_DIGEST_MISMATCH")
    require(receipt["execution_id"] == f"res840-{summary_sha[:24]}", "EXECUTION_IDENTITY_MISMATCH")
    summary = read_json(summary_path)
    require(summary["source"] == {"commit": entry["revision"], "tree": receipt["producer_tree"]},
            "SUMMARY_SOURCE_MISMATCH")
    # Per-case verifier rows (scripts/verify_spatial_hold_observations.py): both replicas must agree,
    # the summary must carry the same rows, and this case's row must be PASS with the packaged disposition.
    report_a = read_json(run / "verification-a.json")
    report_b = read_json(run / "verification-b.json")
    require(report_a == report_b, "VERIFICATION_REPLAY_MISMATCH")
    require(report_a == summary["cases"], "VERIFICATION_SUMMARY_MISMATCH")
    require(len({row["case"] for row in report_a}) == len(report_a), "VERIFICATION_CASE_DUPLICATED")
    rows = [row for row in report_a if row["case"] == entry["case"]]
    require(len(rows) == 1, "VERIFICATION_CASE_MISSING")
    require(rows[0]["source"] == "PASS" and rows[0]["mechanics"] == package["disposition"],
            "VERIFICATION_DISPOSITION_MISMATCH")

    replica_a, replica_b = guarded(run / "a"), guarded(run / "b")
    inventory = replica_inventory(replica_a)
    require(replica_inventory(replica_b) == inventory, "REPLICA_INVENTORY_MISMATCH")
    require(digest(canonical({path: item["sha256"] for path, item in inventory.items()}))
            == summary["inventory_sha256"], "REPLAY_INVENTORY_MISMATCH")

    case = entry["case"]
    manifest_sha = file_digest(replica_a / "SOURCE" / case / "manifest.json")[0]
    manifest = read_json(replica_a / "SOURCE" / case / "manifest.json")
    require(manifest["case_id"] == case, "CASE_IDENTITY_MISMATCH")
    require(receipt["acquisition_id"] == f"res840-{case}-{manifest_sha[:16]}", "ACQUISITION_IDENTITY_MISMATCH")

    sources = {}
    artifacts = {item["path"]: item for item in package["artifacts"]}
    require(artifacts["SOURCE/manifest.json"]["sha256"] == manifest_sha, "SOURCE_MANIFEST_MISMATCH")
    for item in package["artifacts"]:
        source = regular_file(replica_path(replica_a, case, item["path"]))
        require(fingerprint(source) == (item["sha256"], item["bytes"]), f"package artifact mismatch: {item['path']}")

    truth = replica_a / "TRUTH" / case
    require({path.name for path in guarded(truth).iterdir()} == set(TRUTH_840), "TRUTH inventory mismatch")
    listing = read_bytes(regular_file(truth / "checksums.sha256")).decode("ascii")
    reference_sha, reference_bytes = fingerprint(regular_file(truth / "reference.json.gz"))
    require(listing == f"{reference_sha}  reference.json.gz\n", "TRUTH checksum listing mismatch")
    files = []
    for name, (role, media_type) in sorted(TRUTH_840.items()):
        sha, size = file_digest(truth / name)
        require(inventory[f"TRUTH/{case}/{name}"] == {"sha256": sha, "bytes": size}, f"TRUTH replica mismatch: {name}")
        files.append(dict(role=role, original_relative_path=f"TRUTH/{case}/{name}",
                          sha256=sha, bytes=size, media_type=media_type))
        sources[f"TRUTH/{case}/{name}"] = regular_file(truth / name)

    catalog = dict(
        kind=CATALOG_KIND, schema_version=VERSION, package_id=package_id,
        dataset=dict(id=entry["dataset"][0], version=entry["dataset"][1]), case_id=case,
        acquisition_id=package["acquisition_id"], producer_revision=entry["revision"],
        producer_run=dict(id=entry["run"], receipts=dict(
            generation_receipt=receipt_sha, replay_summary=summary_sha,
            verification_a=file_digest(run / "verification-a.json")[0],
            verification_b=file_digest(run / "verification-b.json")[0])),
        source_manifest_sha256=manifest_sha, generation_receipt_sha256=receipt_sha, files=files,
    )
    return catalog, sources


def chain_res524(lake, package_id, package, receipt_sha, receipt, entry, producer_root):
    run = guarded(producer_root / entry["run"])
    case = entry["case"]
    replicas = {name: guarded(run / f"replica-{name}") for name in ("a", "b")}
    executions = {}
    for name in ("a", "b"):
        record = read_json(run / f"execution-{name}.json")
        require(record["replica"] == name and record["generator_commit"] == entry["revision"]
                and record["generator_tree"] == receipt["producer_tree"], "EXECUTION_IDENTITY_MISMATCH")
        require(file_digest(replicas[name] / "run.json")[0] == record["run_sha256"], "EXECUTION_RUN_DIGEST_MISMATCH")
        require(file_digest(replicas[name] / "inventory.json")[0] == record["inventory_sha256"],
                "EXECUTION_INVENTORY_DIGEST_MISMATCH")
        require(file_digest(run / f"verification-{name}.json")[0] == record["verification_sha256"],
                "EXECUTION_VERIFICATION_DIGEST_MISMATCH")
        executions[name] = record
    first, second = executions["a"], executions["b"]
    require(first["execution_id"] != second["execution_id"]
            and all(first[key] == second[key] for key in ("runtime", "executables", "launcher_sha256")),
            "EXECUTION_REPLICAS_MISMATCH")
    require(read_json(run / "verification-a.json") == read_json(run / "verification-b.json"),
            "VERIFICATION_REPLAY_MISMATCH")
    require(receipt["execution_id"] == first["execution_id"]
            and receipt["acquisition_id"] == f"{first['execution_id']}-{case}", "EXECUTION_ACQUISITION_MISMATCH")

    namespaces = ("SOURCE", "DIAGNOSTICS", "TRUTH")
    inventories = {name: namespace_inventory(replicas[name], namespaces) for name in ("a", "b")}
    require(inventories["a"] == inventories["b"], "REPLICA_INVENTORY_MISMATCH")
    flat = {path: item["sha256"] for path, item in inventories["a"].items()}
    for name in ("a", "b"):
        require(read_json(replicas[name] / "inventory.json") == flat, "REPLICA_INVENTORY_RECORD_MISMATCH")

    cases = {name: {c["case_id"]: c for c in executions[name]["cases"]} for name in ("a", "b")}
    require(case in cases["a"] and case in cases["b"], "EXECUTION_CASE_MISSING")
    manifest_sha = file_digest(replicas["a"] / "SOURCE" / case / "manifest.json")[0]
    truth_sha = file_digest(replicas["a"] / "TRUTH" / case / "checksums.sha256")[0]
    for name in ("a", "b"):
        require(cases[name][case]["source_manifest_sha256"] == manifest_sha, "EXECUTION_SOURCE_BINDING_MISMATCH")
        require(cases[name][case]["truth_inventory_sha256"] == truth_sha, "EXECUTION_TRUTH_BINDING_MISMATCH")

    # Expected package artifacts: the replica SOURCE and capture files, plus the disposition witness
    # regenerated by the publisher from the sealed handoff (planar) or from the case (slack).
    expected = {}
    for rel in files_under(replicas["a"] / "SOURCE" / case):
        expected[f"SOURCE/{rel}"] = regular_file(replicas["a"] / "SOURCE" / case / rel)
    expected["DIAGNOSTICS/capture_authority.json"] = regular_file(
        replicas["a"] / "DIAGNOSTICS" / case / "capture_authority.json")
    witness = None
    if entry["kind"] == "slack":
        witness = ("DIAGNOSTICS/slack_refusal.json", canonical({
            "source_manifest_sha256": manifest_sha, "status": SLACK_REFUSAL,
            "refusal": "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"}))
    else:
        handoff = read_json(run / "consumer" / "handoff.json")
        handoff_case = {c["case_id"]: c for c in handoff["cases"]}[case]
        require(handoff_case["source_manifest_sha256"] == manifest_sha, "HANDOFF_SOURCE_BINDING_MISMATCH")
        if handoff_case["geometry_witness"] is not None:
            require(handoff_case["geometry_witness"]["source_manifest_sha256"] == manifest_sha,
                    "WITNESS_SOURCE_BINDING_MISMATCH")
            witness = ("DIAGNOSTICS/geometry_witness.json", canonical(handoff_case["geometry_witness"]))
    artifacts = {item["path"]: item for item in package["artifacts"]}
    expected_paths = set(expected) | ({witness[0]} if witness else set())
    require(set(artifacts) == expected_paths, "PACKAGE_ARTIFACT_SET_MISMATCH")
    sources = {}
    for path, item in artifacts.items():
        if witness and path == witness[0]:
            require((digest(witness[1]), len(witness[1])) == (item["sha256"], item["bytes"]),
                    f"witness mismatch: {path}")
            continue
        source = expected[path]
        require(fingerprint(source) == (item["sha256"], item["bytes"]), f"package artifact mismatch: {path}")

    truth_roles = truth_listing(replicas["a"] / "TRUTH" / case, TRUTH_524)
    truth_b = truth_listing(replicas["b"] / "TRUTH" / case, TRUTH_524)
    require({k: v[2:] for k, v in truth_b.items()} == {k: v[2:] for k, v in truth_roles.items()},
            "TRUTH_REPLICA_DISAGREEMENT")
    files = []
    for name, (role, media_type, sha, size) in sorted(truth_roles.items()):
        files.append(dict(role=role, original_relative_path=f"TRUTH/{case}/{name}",
                          sha256=sha, bytes=size, media_type=media_type))
        sources[f"TRUTH/{case}/{name}"] = regular_file(replicas["a"] / "TRUTH" / case / name)

    catalog = dict(
        kind=CATALOG_KIND, schema_version=VERSION, package_id=package_id,
        dataset=dict(id=entry["dataset"][0], version=entry["dataset"][1]), case_id=case,
        acquisition_id=package["acquisition_id"], producer_revision=entry["revision"],
        producer_revision_authority=entry["authority"],
        producer_run=dict(id=entry["run"], receipts=dict(
            generation_receipt=receipt_sha, execution_a=file_digest(run / "execution-a.json")[0],
            execution_b=file_digest(run / "execution-b.json")[0],
            verification_a=file_digest(run / "verification-a.json")[0],
            verification_b=file_digest(run / "verification-b.json")[0])),
        source_manifest_sha256=manifest_sha, generation_receipt_sha256=receipt_sha, files=files,
    )
    return catalog, sources


def producer_chain(lake, package_id, entry, producer_root):
    """Verify the producer chain for one package and return its catalog and source file map."""
    dataset_id, version = entry["dataset"]
    package = lake.get_package(dataset_id, version, package_id)
    receipt_sha = package["generation_receipt"]
    receipt = read_record(lake.root / "catalog/publications" / f"{receipt_sha}.json", "GenerationReceipt")
    require(receipt["acquisition_id"] == package["acquisition_id"], "receipt acquisition mismatch")
    require(receipt["producer_commit"] == entry["revision"],
            f"PRODUCER_REVISION_MISMATCH recorded={receipt['producer_commit']} required={entry['revision']}")
    require(receipt["producer_tree"] == git_tree(entry["revision"]), "PRODUCER_TREE_MISMATCH")
    if entry["family"] == "res524":
        require(git_is_ancestor(entry["revision"], FROZEN_PRODUCER), "FROZEN_PRODUCER_ANCESTRY_MISMATCH")
        return chain_res524(lake, package_id, package, receipt_sha, receipt, entry, Path(producer_root))
    return chain_res840(lake, package_id, package, receipt_sha, receipt, entry, Path(producer_root))


def validate_catalog(catalog, package_id):
    require(isinstance(catalog, dict) and CATALOG_FIELDS <= catalog.keys()
            <= CATALOG_FIELDS | {AUTHORITY_FIELD}, "catalog fields mismatch")
    require(catalog["kind"] == CATALOG_KIND and catalog["schema_version"] == VERSION
            and catalog["package_id"] == package_id, "catalog identity mismatch")
    if AUTHORITY_FIELD in catalog:
        require(isinstance(catalog[AUTHORITY_FIELD], str) and catalog[AUTHORITY_FIELD], "invalid producer authority")
    require(set(catalog["dataset"]) == {"id", "version"}, "catalog dataset fields mismatch")
    for key in ("id", "version"):
        segments(catalog["dataset"][key])
    require(is_hex(catalog["producer_revision"], 40), "invalid producer revision")
    run = catalog["producer_run"]
    require(set(run) == {"id", "receipts"} and set(run["receipts"]) in (RES840_RECEIPTS, RES524_RECEIPTS),
            "producer run fields")
    require(all(is_hex(value, 64) for value in run["receipts"].values()), "invalid producer receipt digest")
    for key in ("source_manifest_sha256", "generation_receipt_sha256"):
        require(is_hex(catalog[key], 64), f"invalid {key}")
    require(isinstance(catalog["files"], list) and catalog["files"], "catalog has no files")
    for item in catalog["files"]:
        require(isinstance(item, dict) and item.keys() == FILE_FIELDS, "catalog file fields mismatch")
        segments(item["original_relative_path"])
        require(is_hex(item["sha256"], 64) and type(item["bytes"]) is int and item["bytes"] >= 0,
                "invalid catalog file identity")


def install_object(lake, final, expected, write):
    """Exclusive-create a protected object. Identical existing bytes are accepted; other bytes are refused."""
    final = guarded(final)
    if final.exists():
        require(fingerprint(final) == expected, f"immutable collision: {expected[0]}")
        return "EXISTS"
    final.parent.mkdir(parents=True, exist_ok=True)
    staged = final.parent / f".staging-{secrets.token_hex(16)}"
    try:
        with staged.open("xb") as stream:
            actual = write(stream)
            stream.flush()
            os.fsync(stream.fileno())
        require(actual == expected, f"copied bytes differ from the verified source: {expected[0]}")
        install(staged, final, expected)
    finally:
        if staged.exists():
            staged.unlink()
    return "CREATED"


def commit_catalog(lake, package_id, catalog, sources):
    """Install TRUTH objects, the catalog object, then the index. Append-only and idempotent."""
    validate_catalog(catalog, package_id)
    statuses = []
    for item in catalog["files"]:
        source = sources[item["original_relative_path"]]
        expected = (item["sha256"], item["bytes"])
        statuses.append(install_object(lake, lake._zone_object("protected", item["sha256"]), expected,
                                       lambda stream, source=source: fingerprint(regular_file(source), stream)))
    data = canonical(catalog)
    catalog_sha = digest(data)
    statuses.append(install_object(lake, lake._zone_object("protected", catalog_sha),
                                   (catalog_sha, len(data)), lambda stream: _write_all(stream, data)))
    index = canonical(dict(kind=INDEX_KIND, package_id=package_id, catalog_sha256=catalog_sha))
    index_path = guarded(lake.root / "protected/references" / f"{package_id}.json")
    if index_path.exists():
        require(read_bytes(regular_file(index_path)) == index, "protected index conflict: append-only")
        index_status = "EXISTS"
    else:
        index_status = install_index(index_path, index)
    return dict(package_id=package_id, catalog_sha256=catalog_sha, file_count=len(catalog["files"]),
                object_status=sorted(set(statuses)), index_status=index_status)


def _write_all(stream, data):
    stream.write(data)
    return digest(data), len(data)


def install_index(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.parent / f".staging-{secrets.token_hex(16)}"
    try:
        with staged.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        install(staged, path, (digest(data), len(data)))
    finally:
        if staged.exists():
            staged.unlink()
    return "CREATED"


def verify_protected_reference(lake_root, package_id):
    """Re-hash the index, catalog and every referenced protected object for one package."""
    lake = Lake(lake_root)
    require(is_hex(package_id, 64), "invalid package id")
    index_path = regular_file(lake.root / "protected/references" / f"{package_id}.json")
    index_data = read_bytes(index_path)
    index = json.loads(index_data)
    require(canonical(index) == index_data and index.keys() == {"kind", "package_id", "catalog_sha256"}
            and index["kind"] == INDEX_KIND and index["package_id"] == package_id, "index identity mismatch")
    catalog_sha = index["catalog_sha256"]
    require(is_hex(catalog_sha, 64), "invalid catalog digest")
    catalog_path = regular_file(lake._zone_object("protected", catalog_sha))
    catalog_data = read_bytes(catalog_path)
    require(digest(catalog_data) == catalog_sha, "catalog object changed")
    catalog = json.loads(catalog_data)
    require(canonical(catalog) == catalog_data, "noncanonical catalog")
    validate_catalog(catalog, package_id)
    package = read_record(lake.root / "source/packages" / f"{package_id}.json", "SourcePackageManifest")
    require(digest(canonical(package)) == package_id, "package identity mismatch")
    require(catalog["generation_receipt_sha256"] == package["generation_receipt"]
            and catalog["acquisition_id"] == package["acquisition_id"], "catalog package binding mismatch")
    manifests = [item for item in package["artifacts"] if item["path"] == "SOURCE/manifest.json"]
    require(len(manifests) == 1 and manifests[0]["sha256"] == catalog["source_manifest_sha256"],
            "SOURCE_MANIFEST_BINDING_MISMATCH")
    require(fingerprint(regular_file(lake._zone_object("source", manifests[0]["sha256"])))
            == (manifests[0]["sha256"], manifests[0]["bytes"]), "SOURCE_MANIFEST_OBJECT_MISMATCH")
    for item in catalog["files"]:
        obj = regular_file(lake._zone_object("protected", item["sha256"]))
        require(fingerprint(obj) == (item["sha256"], item["bytes"]), f"protected object mismatch: {item['role']}")
    return dict(package_id=package_id, catalog_sha256=catalog_sha, file_count=len(catalog["files"]),
                status="VERIFIED_PROTECTED_REFERENCE")


def register(lake_root, package_id, producer_root):
    lake = Lake(lake_root)
    entry = REGISTRY[package_id]
    catalog, sources = producer_chain(lake, package_id, entry, Path(producer_root))
    return commit_catalog(lake, package_id, catalog, sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-root", required=True, type=Path)
    parser.add_argument("--producer-root", type=Path, default=PRODUCER_ROOT)
    parser.add_argument("--package", action="append", help="package id; repeat or omit for all registry entries")
    parser.add_argument("action", choices=("plan", "register", "verify"))
    args = parser.parse_args()
    packages = args.package or sorted(REGISTRY)
    failed = False
    for package_id in packages:
        try:
            if args.action == "verify":
                result = verify_protected_reference(args.lake_root, package_id)
            elif args.action == "plan":
                lake = Lake(args.lake_root)
                catalog, _ = producer_chain(lake, package_id, REGISTRY[package_id], args.producer_root)
                result = dict(package_id=package_id, status="CHAIN_VERIFIED", file_count=len(catalog["files"]))
            else:
                result = dict(register(args.lake_root, package_id, args.producer_root), status="REGISTERED")
        except (ValueError, OSError) as error:
            failed = True
            result = dict(package_id=package_id, status="REFUSED", reason=str(error))
        print(json.dumps(result, sort_keys=True))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
