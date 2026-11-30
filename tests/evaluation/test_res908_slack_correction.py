"""Post-evaluation correction checks producer diagnostics by exact field and digest."""

import hashlib
import json
import tempfile
import unittest

from evaluation.res908.evaluate import source_object_path
from evaluation.res908.references_v2 import SLACK_CODE_CORRESPONDENCE
from evaluation.res908.run_slack_correction import producer_slack_row


class TestSlackCorrection(unittest.TestCase):
    def test_producer_code_and_source_binding(self):
        source = "a" * 64
        producer = SLACK_CODE_CORRESPONDENCE["producer_code"]
        product = SLACK_CODE_CORRESPONDENCE["product_code"]
        with tempfile.TemporaryDirectory() as root:
            for code, binding, expected in ((producer, source, "PASS"), (product, source, "FAIL"),
                                            (producer + "_OTHER", source, "FAIL"), (producer, "wrong", "FAIL")):
                with self.subTest(code=code, binding=binding):
                    data = json.dumps({"refusal": code, "source_manifest_sha256": binding}).encode()
                    sha = hashlib.sha256(data).hexdigest()
                    path = source_object_path(root, sha)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    case = {"source_manifest": {"sha256": source},
                            "slack_refusal_evidence": {"sha256": sha, "bytes": len(data), "path": "diagnostic"}}
                    self.assertEqual(producer_slack_row(case, root)["status"], expected)
                    path.write_bytes(data + b" ")
                    self.assertEqual(producer_slack_row(case, root)["status"], "FAIL")
