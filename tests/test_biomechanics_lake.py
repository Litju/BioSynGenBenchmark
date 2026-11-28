import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from biosyngen_benchmark import lake


class LakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.lake = lake.Lake(self.root / "lake")
        self.lake.initialize()
        self.source = self.root / "case"
        self.raw = self.source / "SOURCE/manifest.json"
        self.raw.parent.mkdir(parents=True)
        self.content = b'{"test":true}\r\n'
        self.raw.write_bytes(self.content)
        artifact = dict(path="SOURCE/manifest.json", sha256=lake.digest(self.content), bytes=len(self.content),
                        media_type="application/json", role="manifest")
        self.package = self.record("SourcePackageManifest", acquisition_id="acquisition", profile="fixture",
                                   generation_receipt="0" * 64, disposition="DEVELOPMENT_ONLY",
                                   artifacts=[artifact])
        self.receipt = self.record("GenerationReceipt", **{
            name: {"id": "acquisition", "digest": "0" * 64, "revision": "0" * 40}[kind]
            for name, kind in lake.SPEC["records"]["GenerationReceipt"].items()
        })
        self.seal()
        self.dataset = self.record("DatasetManifest", dataset_id="pilot", version="1", packages=[self.sha])

    def seal(self):
        self.receipt["source_inventory"] = lake.digest(lake.canonical(self.package["artifacts"]))
        self.receipt_sha = lake.digest(lake.canonical(self.receipt))
        self.package["generation_receipt"] = self.receipt_sha
        self.sha = lake.digest(lake.canonical(self.package))

    def record(self, kind, **fields):
        return dict(kind=kind, schema_version=lake.VERSION, **fields)

    def publish(self):
        return self.lake.publish_source(
            self.dataset, [(self.source, self.package, self.receipt, self.receipt_sha)]
        )

    def test_byte_identity_and_idempotency(self):
        self.assertEqual(self.publish(), self.publish())
        self.assertEqual(self.lake.list_datasets(), [self.dataset])
        target = self.root / "extracted"
        self.lake.materialize_source("pilot", "1", self.sha, target)
        self.assertEqual((target / "SOURCE/manifest.json").read_bytes(), self.content)

    def test_interrupted_publication_and_retry(self):
        original = lake.install

        for fragment in ("source/packages", "catalog/datasets"):
            with self.subTest(boundary=fragment):
                def interrupt(staged, final, expected):
                    if fragment in final.as_posix():
                        raise RuntimeError("interrupted")
                    return original(staged, final, expected)

                with patch.object(lake, "install", side_effect=interrupt), self.assertRaises(RuntimeError):
                    self.publish()
                self.assertEqual(self.lake.list_datasets(), [])
                with self.assertRaises((ValueError, FileNotFoundError)):
                    self.lake.get_package("pilot", "1", self.sha)
                self.assertTrue(list((self.lake.root / "staging/producer").iterdir()))
        self.publish()
        self.assertEqual(self.lake.list_datasets(), [self.dataset])

    def test_concurrent_retry_and_dataset_collision(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(lambda _: self.publish(), range(4)))
        self.assertEqual(len(set(outcomes)), 1)
        before = self.sha
        self.package["disposition"] = "REFUSED"
        self.seal()
        self.dataset["packages"] = [self.sha]
        with self.assertRaisesRegex(ValueError, "immutable collision"):
            self.publish()
        self.assertEqual(self.lake.get_dataset("pilot", "1")["packages"], [before])

    def test_source_changes_and_trusted_receipt(self):
        self.raw.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.publish()
        self.raw.write_bytes(self.content)
        self.receipt["producer_commit"] = "a" * 40
        with self.assertRaisesRegex(ValueError, "receipt binding"):
            self.publish()
        self.assertEqual(self.lake.list_datasets(), [])

    def test_missing_and_truncated_object(self):
        self.publish()
        obj = self.lake._object(lake.digest(self.content))
        obj.write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "object mismatch"):
            self.lake.list_datasets()
        obj.unlink()
        with self.assertRaises(FileNotFoundError):
            self.lake.list_datasets()

    def test_invalid_version_and_path_aliases(self):
        item = self.package["artifacts"][0]
        for path in ("../secret", "/secret", "C:/secret", "SOURCE/manifest.json.",
                     "SOURCE/CON.csv", "SOURCE/a:secret", "protected/secret", "SOURCE/a\\b",
                     "SOURCE/MANIFEST.JSON", "SOURCE/manifest.json", "SOURCE/manifest.json/ext"):
            with self.subTest(path=path):
                package = copy.deepcopy(self.package)
                package["artifacts"].append(dict(item, path=path))
                with self.assertRaises(ValueError):
                    lake.validate(package, "SourcePackageManifest")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            lake.validate(dict(self.package, schema_version="9.0"), "SourcePackageManifest")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.lake._object("../protected")

    def test_namespace_link(self):
        target = self.root / "elsewhere"
        target.mkdir()
        junction = self.source / "DIAGNOSTICS"
        if sys.platform == "win32":
            subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(junction), str(target)],
                           check=True, capture_output=True)
        else:
            junction.symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "reparse point"):
            self.publish()
        self.assertEqual(self.lake.list_datasets(), [])

    def test_unlisted_source_file(self):
        (self.raw.parent / "unlisted.csv").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            self.publish()


if __name__ == "__main__":
    unittest.main()
