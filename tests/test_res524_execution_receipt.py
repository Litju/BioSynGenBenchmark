import json
from pathlib import Path
import tempfile
import unittest

from scripts.execute_res524_pilot import COMMIT, CONFIG_SHA, CONTRACT, COUNT, SEED, TREE
from scripts.seal_res524_pilot import digest, verify_execution


class PilotExecutionReceiptTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.target = self.root / "replica-a"
        self.target.mkdir()
        self.run = self.target / "run.json"
        self.inventory = self.target / "inventory.json"
        self.verification = self.root / "verification-a.json"
        self.receipt = self.root / "execution-a.json"
        self.run.write_text('{"cases":[{"case_id":"test"}]}', encoding="ascii")
        self.inventory.write_text('{"file":"digest"}', encoding="ascii")
        self.verification.write_text('{"status":"PASS"}', encoding="ascii")
        self.record = {"contract": CONTRACT, "replica": "a", "generator_commit": COMMIT,
                       "generator_tree": TREE, "config_sha256": CONFIG_SHA, "base_seed": SEED,
                       "count": COUNT, "cases": [{"case_id": "test"}],
                       "run_sha256": digest(self.run), "inventory_sha256": digest(self.inventory),
                       "verification_sha256": digest(self.verification)}

    def write(self):
        self.receipt.write_text(json.dumps(self.record), encoding="ascii")
        return digest(self.receipt)

    def test_accepts_bound_execution(self):
        self.assertEqual(verify_execution(self.root, "a", self.write()), self.record)

    def test_refuses_untrusted_receipt_even_when_artifacts_match(self):
        trusted = self.write()
        self.record["runtime"] = {"python": "substituted"}
        self.write()
        with self.assertRaisesRegex(ValueError, "TRUSTED_EXECUTION_RECEIPT_MISMATCH"):
            verify_execution(self.root, "a", trusted)

    def test_refuses_wrong_commit_tree_config(self):
        for key in ("generator_commit", "generator_tree", "config_sha256"):
            with self.subTest(field=key):
                old = self.record[key]
                self.record[key] = "0" * len(old)
                with self.assertRaisesRegex(ValueError, "EXECUTION_IDENTITY_MISMATCH"):
                    verify_execution(self.root, "a", self.write())
                self.record[key] = old

    def test_refuses_stale_reports_or_substituted_run_inventory(self):
        trusted = self.write()
        for path in (self.run, self.inventory, self.verification):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "EXECUTION_ARTIFACT_MISMATCH"):
                    verify_execution(self.root, "a", trusted)
                path.write_bytes(original)

    def test_refuses_inconsistent_case_inventory(self):
        self.record["cases"] = []
        with self.assertRaisesRegex(ValueError, "EXECUTION_CASE_MISMATCH"):
            verify_execution(self.root, "a", self.write())

    def test_refuses_missing_receipt(self):
        with self.assertRaisesRegex(ValueError, "TRUSTED_EXECUTION_RECEIPT_MISMATCH"):
            verify_execution(self.root, "a", "0" * 64)
