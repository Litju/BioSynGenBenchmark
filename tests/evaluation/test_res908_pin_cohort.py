"""RES-908 pin_cohort tests. Everything runs on temp copies of spec-v2.json and spec-v2.sha256; the committed
files are never written. Lake-backed supersession is used when the public lake is present."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import pin_cohort as PC  # noqa: E402

RES908 = REPO / "evaluation" / "res908"
LAKE = Path(E2.LAKE_ROOT_DEFAULT)
SUPERSEDED = "plate2bar-6b53c71ad8f9-60a16491-dbc7623342ad"


def _log_records(spec, *, revision="a" * 40, native="b" * 64):
    out = []
    for case in spec["cases"]:
        out.append({"package_id": case["package_id"],
                    "attempt_id": "plate2bar-" + case["package_id"][:12] + "-" + revision[:8] + "-0001",
                    "source_manifest_sha256": case["source_manifest"]["sha256"],
                    "consumer_revision": revision, "native_build": native, "image_id": "img-final",
                    "projection_id": "P2B-CONSUMER-PROJECTION-1.2", "projection_policy": "pol-final"})
    return out


class PinCohort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.spec_path = self.dir / "spec-v2.json"
        self.hash_path = self.dir / "spec-v2.sha256"
        shutil.copy(RES908 / "spec-v2.json", self.spec_path)
        shutil.copy(RES908 / "spec-v2.sha256", self.hash_path)
        self.spec = json.loads(self.spec_path.read_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def _log(self, records, name="log.jsonl"):
        path = self.dir / name
        path.write_text("\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n", encoding="utf-8")
        return path

    def _run(self, log, **kw):
        return PC.run(log, spec_path=self.spec_path, hash_path=self.hash_path, lake_root=E2.LAKE_ROOT_DEFAULT, **kw)

    def _snapshot(self):
        return self.spec_path.read_bytes(), self.hash_path.read_bytes()

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_pin_writes_a_verifiable_spec_and_hash_file(self):
        result = self._run(self._log(_log_records(self.spec)))
        self.assertEqual(result["status"], "PINNED")
        spec = json.loads(self.spec_path.read_bytes())
        self.assertEqual(E.spec_digest(spec), spec["spec_sha256"])
        self.assertEqual(self.hash_path.read_text().split()[0], spec["spec_sha256"])
        self.assertEqual(spec["consumer"]["pin_status"], "PINNED_PUBLICATION")
        self.assertEqual(spec["consumer"]["consumer_revision"], "a" * 40)
        self.assertTrue(all(not c["consumer_attempt_id"].startswith("PENDING") for c in spec["cases"]))
        # the spec loads through the v2 loader, so admission custody holds
        loaded, _ = E2.load_spec_v2(self.spec_path, self.hash_path)
        self.assertEqual(loaded["spec_sha256"], spec["spec_sha256"])

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_pin_is_deterministic(self):
        log = self._log(_log_records(self.spec))
        self._run(log)
        first = self._snapshot()
        self._run(log)
        self.assertEqual(self._snapshot(), first)

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_check_mode_does_not_write(self):
        before = self._snapshot()
        result = self._run(self._log(_log_records(self.spec)), check=True)
        self.assertEqual(result["status"], "VALID_NOT_WRITTEN")
        self.assertEqual(self._snapshot(), before)

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_refusals_write_nothing(self):
        cases = {
            "missing package": _log_records(self.spec)[:-1],
            "extra package": _log_records(self.spec) + [dict(_log_records(self.spec)[0], package_id="f" * 64)],
            "superseded attempt": [dict(r, attempt_id=SUPERSEDED) if i == 0 else r
                                   for i, r in enumerate(_log_records(self.spec))],
            "source digest mismatch": [dict(r, source_manifest_sha256="0" * 64) if i == 0 else r
                                       for i, r in enumerate(_log_records(self.spec))],
            "old head": _log_records(self.spec, revision="17437d0078a1b64e47f39c0cd757beeba9435180"),
            "not a commit": _log_records(self.spec, revision="xyz"),
            "mixed native": [dict(r, native_build="c" * 64) if i == 0 else r
                             for i, r in enumerate(_log_records(self.spec))],
            "placeholder image": [dict(r, image_id="PENDING_PUBLICATION") for r in _log_records(self.spec)],
        }
        before = self._snapshot()
        for name, records in cases.items():
            with self.subTest(name):
                with self.assertRaises(PC.PinRefused):
                    self._run(self._log(records, name=name.replace(" ", "_") + ".jsonl"))
                self.assertEqual(self._snapshot(), before)

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_log_fields_are_exact(self):
        records = _log_records(self.spec)
        records[0].pop("image_id")
        with self.assertRaises(PC.PinRefused):
            self._run(self._log(records, name="badfields.jsonl"))

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_pinned_spec_admits_with_isolation_records(self):
        self._run(self._log(_log_records(self.spec)))
        spec, _ = E2.load_spec_v2(self.spec_path, self.hash_path)
        iso = {"image_id": "img-final", "docker_argv_sha256": "d" * 64, "probe_summary_sha256": "p" * 64,
               "probe_passed": True, "projection_id": "P2B-CONSUMER-PROJECTION-1.2", "projection_policy": "pol-final"}
        recs = {c["case_key"]: {"attempt_id": c["consumer_attempt_id"], "package_id": c["package_id"],
                                "source_manifest_sha256": c["source_manifest"]["sha256"],
                                "consumer_revision": "a" * 40, "native_build": "b" * 64,
                                "isolation": dict(iso, native_extension_sha256="b" * 64)}
                for c in spec["cases"]}
        self.assertEqual(E2.admit_cohort(spec, recs, E2.load_supersession(LAKE))["status"], "ADMITTED")


class Leftovers(unittest.TestCase):
    def test_spec_text_has_no_v1_contradictions(self):
        text = (RES908 / "spec-v2.json").read_text(encoding="utf-8")
        for stale in ("Envelope about the vertex centroid", "f = 2*fc/fs", "exact equality of rationals (num/den strings) with the independent",
                      "LEAD DECISION", "1 - 0.0005/n"):
            self.assertNotIn(stale, text, stale)


if __name__ == "__main__":
    unittest.main()
