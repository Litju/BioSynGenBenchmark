"""Protected reference registration tests. Every byte here is synthetic; no producer truth is used."""

import json
import os
from pathlib import Path
import tempfile
import unittest

from biosyngen_benchmark.lake import Lake, canonical, digest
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
                    source_manifest_sha256="6" * 64, generation_receipt_sha256=self.package["generation_receipt"],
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


if __name__ == "__main__":
    unittest.main()
