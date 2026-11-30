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
FILE_FIELDS = {"role", "original_relative_path", "sha256", "bytes", "media_type"}
RECEIPT_FIELDS = {"generation_receipt", "replay_summary", "verification_a", "verification_b"}
REPO = Path(__file__).resolve().parents[1]
PRODUCER_ROOT = Path("E:/Data/Projects/BioSynGenBenchmark")
CHUNK = 1024 * 1024

RES524_REVISION = "8c18d818d580cae81ce7104c52a0e4110fe64401"
RES840_REVISION = "2553b36f38bad7307d429d58950b7c6ee61a3afc"
RES840_SUMMARY = "039e5c13346f3b99f6759e1a8ac8019162e8281ae0a7346c99995065a4f33368"
TRUTH_FILES = {"reference.json.gz": ("truth-reference", "application/gzip"),
               "checksums.sha256": ("truth-checksums", "text/plain")}

# Package -> producer expectations. The planar entries require the owner's revision 8c18d818;
# the RES-840 entries require the qualified replay 2553b36 recorded by the spatial publication.
REGISTRY = {
    "827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98": dict(
        family="res524", dataset=("res524-planar-development", "3"), case="trial-00000524-0000",
        run="runs/i3/res524/working/lake-successor-20261128", revision=RES524_REVISION),
    "9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b": dict(
        family="res524", dataset=("res524-planar-development", "3"), case="trial-00000524-0002",
        run="runs/i3/res524/working/lake-successor-20261128", revision=RES524_REVISION),
    "bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4": dict(
        family="res524", dataset=("res524-planar-development", "3"), case="trial-00000524-0001",
        run="runs/i3/res524/working/lake-successor-20261128", revision=RES524_REVISION),
    "bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6": dict(
        family="res524", dataset=("res524-slack-negative", "2"), case="trial-00000525-0000",
        run="runs/i3/res524/working/slack-successor-20261128", revision=RES524_REVISION),
    "ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="nominal_0p3s_red_window",
        run="runs/i3/res840/working/lake-2553b36-20261128", revision=RES840_REVISION, summary=RES840_SUMMARY),
    "bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="bar_push_40N_50ms",
        run="runs/i3/res840/working/lake-2553b36-20261128", revision=RES840_REVISION, summary=RES840_SUMMARY),
    "19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="pelvis_push_60N_100ms",
        run="runs/i3/res840/working/lake-2553b36-20261128", revision=RES840_REVISION, summary=RES840_SUMMARY),
    "02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508": dict(
        family="res840", dataset=("res840-spatial-hold", "1"), case="finger_release_at_1s",
        run="runs/i3/res840/working/lake-2553b36-20261128", revision=RES840_REVISION, summary=RES840_SUMMARY),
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
    data = read_bytes(regular_file(path))
    return json.loads(data)


@lru_cache(maxsize=None)
def git_tree(revision):
    return subprocess.check_output(["git", "-C", str(REPO), "rev-parse", f"{revision}^{{tree}}"],
                                   text=True).strip()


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


def replica_path(replica, case, artifact_path):
    zone, rest = artifact_path.split("/", 1)
    require(zone in ("SOURCE", "DIAGNOSTICS"), f"unexpected package artifact zone: {artifact_path}")
    return replica / zone / case / rest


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
    require(entry["family"] == "res840", "PRODUCER_LAYOUT_NOT_IMPLEMENTED: only the RES-840 layout is verified")

    run = guarded(producer_root / entry["run"])
    summary_path = regular_file(run / "summary.json")
    summary_sha = fingerprint(summary_path)[0]
    require(summary_sha == entry["summary"] == receipt["configuration"], "SUMMARY_DIGEST_MISMATCH")
    require(receipt["execution_id"] == f"res840-{summary_sha[:24]}", "EXECUTION_IDENTITY_MISMATCH")
    summary = read_json(summary_path)
    require(summary["source"] == {"commit": entry["revision"], "tree": receipt["producer_tree"]},
            "SUMMARY_SOURCE_MISMATCH")

    replica_a, replica_b = guarded(run / "a"), guarded(run / "b")
    inventory = replica_inventory(replica_a)
    require(replica_inventory(replica_b) == inventory, "REPLICA_INVENTORY_MISMATCH")
    require(digest(canonical({path: item["sha256"] for path, item in inventory.items()}))
            == summary["inventory_sha256"], "REPLAY_INVENTORY_MISMATCH")

    case = entry["case"]
    manifest_sha = fingerprint(regular_file(replica_a / "SOURCE" / case / "manifest.json"))[0]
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
    names = {path.name for path in guarded(truth).iterdir()}
    require(names == set(TRUTH_FILES), "TRUTH inventory mismatch")
    listing = read_bytes(regular_file(truth / "checksums.sha256")).decode("ascii")
    reference_sha, reference_bytes = fingerprint(regular_file(truth / "reference.json.gz"))
    require(listing == f"{reference_sha}  reference.json.gz\n", "TRUTH checksum listing mismatch")
    files = []
    for name, (role, media_type) in sorted(TRUTH_FILES.items()):
        source = regular_file(truth / name)
        sha, size = fingerprint(source)
        require(replica_inventory(replica_b)[f"TRUTH/{case}/{name}"] == {"sha256": sha, "bytes": size},
                f"TRUTH replica mismatch: {name}")
        files.append(dict(role=role, original_relative_path=f"TRUTH/{case}/{name}",
                          sha256=sha, bytes=size, media_type=media_type))
        sources[f"TRUTH/{case}/{name}"] = source

    catalog = dict(
        kind=CATALOG_KIND, schema_version=VERSION, package_id=package_id,
        dataset=dict(id=dataset_id, version=version), case_id=case, acquisition_id=package["acquisition_id"],
        producer_revision=entry["revision"],
        producer_run=dict(id=entry["run"], receipts=dict(
            generation_receipt=receipt_sha, replay_summary=summary_sha,
            verification_a=fingerprint(regular_file(run / "verification-a.json"))[0],
            verification_b=fingerprint(regular_file(run / "verification-b.json"))[0])),
        source_manifest_sha256=manifest_sha, generation_receipt_sha256=receipt_sha, files=files,
    )
    return catalog, sources


def validate_catalog(catalog, package_id):
    require(isinstance(catalog, dict) and catalog.keys() == CATALOG_FIELDS, "catalog fields mismatch")
    require(catalog["kind"] == CATALOG_KIND and catalog["schema_version"] == VERSION
            and catalog["package_id"] == package_id, "catalog identity mismatch")
    require(set(catalog["dataset"]) == {"id", "version"}, "catalog dataset fields mismatch")
    for key in ("id", "version"):
        segments(catalog["dataset"][key])
    require(is_hex(catalog["producer_revision"], 40), "invalid producer revision")
    run = catalog["producer_run"]
    require(set(run) == {"id", "receipts"} and set(run["receipts"]) == RECEIPT_FIELDS, "producer run fields")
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
