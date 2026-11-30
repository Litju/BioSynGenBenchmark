"""Protected reference registration tests. Every byte here is synthetic; no producer truth is used."""

import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest import mock
import unittest

from biosyngen_benchmark.lake import SPEC, VERSION, Lake, canonical, digest
from scripts import register_protected_reference as steward


def link_or_skip(test, source, target):
    try:
        os.symlink(source, target)
    except (OSError, NotImplementedError) as error:
        test.skipTest(f"symlinks unavailable: {error}")


class ProtectedReferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lake = Lake(self.root / "lake")
        self.lake.initialize()
        self.producer = self.root / "producer"
        self.truth = self.producer / "TRUTH" / "synthetic_case"
        self.truth.mkdir(parents=True)
        self.reference = b"synthetic reference bytes\n"
        self.reference_sha = digest(self.reference)
        (self.truth / "reference.json.gz").write_bytes(self.reference)
        listing = f"{self.reference_sha}  reference.json.gz\n".encode("ascii")
        (self.truth / "checksums.sha256").write_bytes(listing)
        self.listing = listing
        self.package = self.write_package()
        self.package_id = digest(canonical(self.package))
        package_path = self.lake.root / "source/packages" / f"{self.package_id}.json"
        package_path.write_bytes(canonical(self.package))
        manifest_artifact = self.package["artifacts"][0]
        manifest_object = self.lake._zone_object("source", manifest_artifact["sha256"])
        manifest_object.parent.mkdir(parents=True, exist_ok=True)
        manifest_object.write_bytes(b'{"synthetic":true}\n')

    def write_package(self):
        manifest = b'{"synthetic":true}\n'
        artifact = dict(path="SOURCE/manifest.json", sha256=digest(manifest), bytes=len(manifest),
                        media_type="application/json", role="native-source")
        return dict(kind="SourcePackageManifest", schema_version=steward.VERSION, acquisition_id="synthetic-acq",
                    profile="SYNTHETIC-FIXTURE", generation_receipt="1" * 64, disposition="SYNTHETIC",
                    artifacts=[artifact])

    def catalog(self, reference_sha=None, listing=None):
        reference_sha = reference_sha or self.reference_sha
        files = [
            dict(role="truth-checksums", original_relative_path="TRUTH/synthetic_case/checksums.sha256",
                 sha256=digest(self.listing if listing is None else listing),
                 bytes=len(self.listing if listing is None else listing), media_type="text/plain"),
            dict(role="truth-reference", original_relative_path="TRUTH/synthetic_case/reference.json.gz",
                 sha256=reference_sha, bytes=len(self.reference), media_type="application/gzip"),
        ]
        return dict(kind=steward.CATALOG_KIND, schema_version=steward.VERSION, package_id=self.package_id,
                    dataset=dict(id="synthetic-dataset", version="1"), case_id="synthetic_case",
                    acquisition_id="synthetic-acq", producer_revision="0" * 40,
                    producer_run=dict(id="runs/synthetic", receipts=dict(
                        generation_receipt="2" * 64, replay_summary="3" * 64,
                        verification_a="4" * 64, verification_b="5" * 64)),
                    source_manifest_sha256=self.package["artifacts"][0]["sha256"],
                    generation_receipt_sha256=self.package["generation_receipt"],
                    files=sorted(files, key=lambda item: item["original_relative_path"]))

    def sources(self):
        return {"TRUTH/synthetic_case/reference.json.gz": self.truth / "reference.json.gz",
                "TRUTH/synthetic_case/checksums.sha256": self.truth / "checksums.sha256"}

    def commit(self, catalog=None):
        return steward.commit_catalog(self.lake, self.package_id, catalog or self.catalog(), self.sources())

    def index_path(self):
        return self.lake.root / "protected/references" / f"{self.package_id}.json"

    def test_registration_is_idempotent_and_verifies(self):
        first = self.commit()
        self.assertEqual(first["index_status"], "CREATED")
        index_bytes = self.index_path().read_bytes()
        second = self.commit()
        self.assertEqual(second["object_status"], ["EXISTS"])
        self.assertEqual(second["index_status"], "EXISTS")
        self.assertEqual(self.index_path().read_bytes(), index_bytes)
        result = steward.verify_protected_reference(self.lake.root, self.package_id)
        self.assertEqual(result["status"], "VERIFIED_PROTECTED_REFERENCE")
        self.assertEqual(result["file_count"], 2)
        self.assertEqual(result["catalog_sha256"], first["catalog_sha256"])
        index = json.loads(index_bytes)
        self.assertEqual(index, {"kind": "ProtectedReferenceIndex", "package_id": self.package_id,
                                 "catalog_sha256": first["catalog_sha256"]})

    def test_source_bytes_not_matching_declared_digest_are_refused(self):
        catalog = self.catalog(reference_sha="7" * 64)
        with self.assertRaises(ValueError):
            self.commit(catalog)
        self.assertFalse(self.index_path().exists())
        self.assertFalse((self.lake.root / "protected/objects/sha256/77" / ("7" * 64)).exists())

    def test_different_existing_object_is_refused_and_preserved(self):
        target = self.lake._zone_object("protected", self.reference_sha)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"different bytes at the same identity\n")
        before = target.read_bytes()
        with self.assertRaises(ValueError):
            self.commit()
        self.assertEqual(target.read_bytes(), before)
        self.assertFalse(self.index_path().exists())

    def test_tampered_protected_object_fails_verification(self):
        self.commit()
        target = self.lake._zone_object("protected", self.reference_sha)
        with target.open("r+b") as stream:
            stream.write(b"X")
        with self.assertRaises(ValueError):
            steward.verify_protected_reference(self.lake.root, self.package_id)

    def test_conflicting_index_is_refused_append_only(self):
        self.commit()
        self.index_path().write_bytes(canonical(dict(kind="ProtectedReferenceIndex", package_id=self.package_id,
                                                     catalog_sha256="8" * 64)))
        with self.assertRaises(ValueError):
            self.commit()

    def test_hard_linked_source_is_refused(self):
        alias = self.root / "alias.gz"
        try:
            os.link(self.truth / "reference.json.gz", alias)
        except OSError as error:
            self.skipTest(f"hard links unavailable: {error}")
        with self.assertRaises(ValueError):
            self.commit()
        self.assertFalse(self.index_path().exists())

    def test_symlinked_source_is_refused(self):
        real = self.root / "real.gz"
        real.write_bytes(self.reference)
        link = self.root / "linked.gz"
        link_or_skip(self, real, link)
        sources = self.sources()
        sources["TRUTH/synthetic_case/reference.json.gz"] = link
        with self.assertRaises(ValueError):
            steward.commit_catalog(self.lake, self.package_id, self.catalog(), sources)
        self.assertFalse(self.index_path().exists())

    def test_linked_protected_ancestor_is_refused(self):
        references = self.lake.root / "protected/references"
        references.rmdir()
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        link_or_skip(self, elsewhere, references)
        with self.assertRaises(ValueError):
            self.commit()

    def test_malformed_catalog_is_refused_before_any_write(self):
        catalog = self.catalog()
        del catalog["producer_revision"]
        with self.assertRaises(ValueError):
            self.commit(catalog)
        self.assertFalse(self.index_path().exists())
        written = [path for path in (self.lake.root / "protected/objects/sha256").rglob("*") if path.is_file()]
        self.assertEqual(written, [])


    def test_res524_shaped_catalog_with_authority_round_trips(self):
        catalog = self.catalog()
        catalog["producer_run"] = dict(id="runs/synthetic", receipts=dict(
            generation_receipt="2" * 64, execution_a="3" * 64, execution_b="4" * 64,
            verification_a="5" * 64, verification_b="5" * 64))
        catalog["producer_revision_authority"] = "synthetic authority text"
        self.commit(catalog)
        result = steward.verify_protected_reference(self.lake.root, self.package_id)
        self.assertEqual(result["status"], "VERIFIED_PROTECTED_REFERENCE")

    def test_unknown_receipt_set_or_empty_authority_is_refused(self):
        catalog = self.catalog()
        catalog["producer_run"]["receipts"]["unexpected"] = "6" * 64
        with self.assertRaises(ValueError):
            self.commit(catalog)
        catalog = self.catalog()
        catalog["producer_revision_authority"] = ""
        with self.assertRaises(ValueError):
            self.commit(catalog)
        self.assertFalse(self.index_path().exists())

    def test_truth_listing_refuses_unlisted_and_mismatched_files(self):
        roles = {"reference.json": ("truth-reference", "application/json"),
                 "checksums.sha256": ("truth-checksums", "text/plain")}
        truth = self.root / "truth524"
        truth.mkdir()
        (truth / "reference.json").write_bytes(self.reference)
        listing = f"{self.reference_sha}  reference.json\n".encode("ascii")
        (truth / "checksums.sha256").write_bytes(listing)
        result = steward.truth_listing(truth, roles)
        self.assertEqual(sorted(result), ["checksums.sha256", "reference.json"])
        (truth / "extra.csv").write_bytes(b"unlisted\n")
        with self.assertRaises(ValueError):
            steward.truth_listing(truth, roles)
        (truth / "extra.csv").unlink()
        (truth / "checksums.sha256").write_bytes(f"{'9' * 64}  reference.json\n".encode("ascii"))
        with self.assertRaises(ValueError):
            steward.truth_listing(truth, roles)


    def test_verify_refuses_catalog_bound_to_another_source_manifest(self):
        catalog = self.catalog()
        catalog["source_manifest_sha256"] = "6" * 64
        self.commit(catalog)
        with self.assertRaisesRegex(ValueError, "SOURCE_MANIFEST_BINDING_MISMATCH"):
            steward.verify_protected_reference(self.lake.root, self.package_id)


class ProducerChainTests(unittest.TestCase):
    """Synthetic RES-840-shaped producer run, published through the real lake publication path."""

    REVISION = "a" * 40
    TREE = "b" * 40
    CASE = "synthetic_case"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lake = Lake(self.root / "lake")
        self.lake.initialize()
        self.producer = self.root / "producer"
        self.run = self.producer / "runs/synthetic"
        self.patch = mock.patch.object(steward, "git_tree", lambda revision: self.TREE)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def write_replica(self, replica, manifest, drop_truth_entry=False):
        files = {
            f"SOURCE/{self.CASE}/manifest.json": manifest,
            f"SOURCE/{self.CASE}/streams/angle.csv": b"sample_index,time_s\n0,0.0\n",
            f"DIAGNOSTICS/{self.CASE}/capture_authority.json": b'{"synthetic":true}\n',
            f"TRUTH/{self.CASE}/reference.json.gz": b"synthetic reference bytes\n",
        }
        reference_sha = digest(files[f"TRUTH/{self.CASE}/reference.json.gz"])
        listing = "" if drop_truth_entry else f"{reference_sha}  reference.json.gz\n"
        files[f"TRUTH/{self.CASE}/checksums.sha256"] = listing.encode("ascii")
        for relative, data in files.items():
            (replica / relative).parent.mkdir(parents=True, exist_ok=True)
            (replica / relative).write_bytes(data)

    def build(self, *, manifest_in_package=None, drop_truth_entry=False, extra_in_b=False, rows=None):
        manifest = b'{"case_id": "synthetic_case", "profile_id": "SYNTHETIC"}\n'
        for replica in ("a", "b"):
            self.write_replica(self.run / replica, manifest, drop_truth_entry)
        if extra_in_b:
            (self.run / "b" / "extra.txt").write_bytes(b"unlisted\n")
        inventory = {path.relative_to(self.run / "a").as_posix(): digest(path.read_bytes())
                     for path in (self.run / "a").rglob("*") if path.is_file()}
        report = rows if rows is not None else [dict(case=self.CASE, source="PASS", mechanics="RECEIVING_HOLD_QUALIFIED")]
        summary = {"source": {"commit": self.REVISION, "tree": self.TREE}, "platform": "Windows",
                   "replayed_files": len(inventory), "cases": report,
                   "inventory_sha256": digest(canonical(inventory))}
        self.run.mkdir(parents=True, exist_ok=True)
        (self.run / "summary.json").write_bytes(canonical(summary))
        for replica in ("a", "b"):
            (self.run / f"verification-{replica}.json").write_bytes(canonical(report))
        summary_sha = digest(canonical(summary))
        # Publish the package from a case view, as the producer publisher does.
        view = self.root / "view"
        shutil.copytree(self.run / "a" / "SOURCE" / self.CASE, view / "SOURCE")
        shutil.copytree(self.run / "a" / "DIAGNOSTICS" / self.CASE, view / "DIAGNOSTICS")
        if manifest_in_package is not None:
            (view / "SOURCE/manifest.json").write_bytes(manifest_in_package)
        artifacts = []
        for base, prefix in ((view / "SOURCE", "SOURCE/"), (view / "DIAGNOSTICS", "DIAGNOSTICS/")):
            for path in sorted(p for p in base.rglob("*") if p.is_file()):
                data = path.read_bytes()
                artifacts.append(dict(path=prefix + path.relative_to(base).as_posix(), sha256=digest(data),
                                      bytes=len(data), media_type="application/octet-stream", role="native-source"))
        artifacts.sort(key=lambda item: item["path"])
        manifest_sha = digest(manifest)
        receipt = {name: {"id": "x", "digest": "0" * 64, "revision": "0" * 40}[kind]
                   for name, kind in SPEC["records"]["GenerationReceipt"].items()}
        receipt.update(kind="GenerationReceipt", schema_version=VERSION,
                       execution_id=f"res840-{summary_sha[:24]}", world_id="world-synthetic",
                       acquisition_id=f"res840-{self.CASE}-{manifest_sha[:16]}",
                       producer_commit=self.REVISION, producer_tree=self.TREE, configuration=summary_sha,
                       source_inventory=digest(canonical(artifacts)))
        receipt_sha = digest(canonical(receipt))
        package = dict(kind="SourcePackageManifest", schema_version=VERSION,
                       acquisition_id=receipt["acquisition_id"], profile="BSMB-SPATIAL-HOLD-FORCE-LPT-1.0",
                       generation_receipt=receipt_sha, disposition="RECEIVING_HOLD_QUALIFIED", artifacts=artifacts)
        package_sha = digest(canonical(package))
        dataset = dict(kind="DatasetManifest", schema_version=VERSION, dataset_id="synthetic-spatial",
                       version="1", packages=[package_sha])
        self.lake.publish_source(dataset, [(view, package, receipt, receipt_sha)])
        self.entry = dict(family="res840", dataset=("synthetic-spatial", "1"), case=self.CASE,
                          run="runs/synthetic", revision=self.REVISION, summary=summary_sha)
        self.package_id = package_sha

    def chain(self, entry=None):
        return steward.producer_chain(self.lake, self.package_id, entry or self.entry, self.producer)

    def test_consistent_producer_run_verifies(self):
        self.build()
        catalog, sources = self.chain()
        self.assertEqual(catalog["producer_revision"], self.REVISION)
        self.assertEqual(sorted(item["role"] for item in catalog["files"]), ["truth-checksums", "truth-reference"])
        self.assertEqual(set(sources), {f"TRUTH/{self.CASE}/checksums.sha256", f"TRUTH/{self.CASE}/reference.json.gz"})

    def test_wrong_revision_is_refused(self):
        self.build()
        entry = dict(self.entry, revision="c" * 40)
        with self.assertRaisesRegex(ValueError, "PRODUCER_REVISION_MISMATCH"):
            self.chain(entry)

    def test_wrong_producer_tree_is_refused(self):
        self.build()
        with mock.patch.object(steward, "git_tree", lambda revision: "d" * 40):
            with self.assertRaisesRegex(ValueError, "PRODUCER_TREE_MISMATCH"):
                self.chain()

    def test_manifest_mismatch_between_package_and_replica_is_refused(self):
        self.build(manifest_in_package=b'{"case_id": "synthetic_case", "profile_id": "ALTERED"}\n')
        with self.assertRaisesRegex(ValueError, "SOURCE_MANIFEST_MISMATCH"):
            self.chain()

    def test_replica_inventory_mismatch_is_refused(self):
        self.build(extra_in_b=True)
        with self.assertRaisesRegex(ValueError, "REPLICA_INVENTORY_MISMATCH"):
            self.chain()

    def test_missing_truth_listing_entry_is_refused(self):
        self.build(drop_truth_entry=True)
        with self.assertRaisesRegex(ValueError, "TRUTH checksum listing mismatch"):
            self.chain()

    def test_verifier_rows_must_agree_with_summary_and_disposition(self):
        self.build(rows=[dict(case=self.CASE, source="PASS", mechanics="RECEIVING_HOLD_QUALIFIED")])
        altered = canonical([dict(case=self.CASE, source="PASS", mechanics="NUMERICAL_NOT_QUALIFIED")])
        (self.run / "verification-b.json").write_bytes(altered)
        with self.assertRaisesRegex(ValueError, "VERIFICATION_REPLAY_MISMATCH"):
            self.chain()

    def test_verifier_row_not_pass_is_refused(self):
        self.build(rows=[dict(case=self.CASE, source="FAIL", mechanics="RECEIVING_HOLD_QUALIFIED")])
        with self.assertRaisesRegex(ValueError, "VERIFICATION_DISPOSITION_MISMATCH"):
            self.chain()


if __name__ == "__main__":
    unittest.main()
