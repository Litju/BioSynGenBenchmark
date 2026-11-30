"""RES-908 pin_cohort tests. Pins are written only to temp paths; the committed rules spec is never written.
Lake-backed supersession is used when the public lake is present."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import pin_cohort as PC  # noqa: E402

RES908 = REPO / "evaluation" / "res908"
LAKE = Path(E2.LAKE_ROOT_DEFAULT)
SUPERSEDED = "plate2bar-6b53c71ad8f9-60a16491-dbc7623342ad"


POLICY = {"policy_schema": "P2B-CONSUMER-PROJECTION-1.2", "key_policy_sha256": "k" * 64}


def _log_records(spec, *, revision="a" * 40, native="b" * 64):
    return [{"package_id": c["package_id"],
             "attempt_id": "plate2bar-" + c["package_id"][:12] + "-" + revision[:8] + "-0001",
             "source_manifest_sha256": c["source_manifest"]["sha256"],
             "consumer_revision": revision, "native_build": native, "image_id": "img-final",
             "projection_id": "P2B-PROJ-" + c["package_id"][:12], "projection_policy": POLICY}
            for c in spec["cases"]]


@unittest.skipUnless(LAKE.exists(), "lake not present")
class PinCohort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.spec, _ = E2.load_spec_v2()
        self.spec_bytes = (RES908 / "spec-v2.json").read_bytes()
        self.hash_bytes = (RES908 / "spec-v2.sha256").read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def _log(self, records, name="log.jsonl"):
        path = self.dir / name
        path.write_text("\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n", encoding="utf-8")
        return path

    def _run(self, log, **kw):
        return PC.run(log, spec_path=RES908 / "spec-v2.json", lake_root=E2.LAKE_ROOT_DEFAULT,
                      pins_path=self.dir / "cohort-pins-v2.json", sha_path=self.dir / "cohort-pins-v2.sha256",
                      log_out=self.dir / "cohort-publication-log-v2.jsonl", **kw)

    def _pins_snapshot(self):
        names = ("cohort-pins-v2.json", "cohort-pins-v2.sha256", "cohort-publication-log-v2.jsonl")
        return {n: (self.dir / n).read_bytes() if (self.dir / n).exists() else None for n in names}

    def test_pin_writes_pins_and_never_touches_the_rules(self):
        self._run(self._log(_log_records(self.spec)))
        self.assertEqual((RES908 / "spec-v2.json").read_bytes(), self.spec_bytes)
        self.assertEqual((RES908 / "spec-v2.sha256").read_bytes(), self.hash_bytes)
        pins = E2.load_pins(self.spec, pins_path=self.dir / "cohort-pins-v2.json",
                            sha_path=self.dir / "cohort-pins-v2.sha256", log_path=self.dir / "cohort-publication-log-v2.jsonl")
        self.assertEqual(pins["spec_rules_sha256"], self.spec["spec_rules_sha256"])
        self.assertEqual(pins["consumer"]["consumer_revision"], "a" * 40)
        self.assertEqual(pins["consumer"]["projection_policy"], POLICY)
        self.assertNotIn("projection_id", pins["consumer"])
        self.assertEqual(len({c["projection_id"] for c in pins["cases"]}), len(pins["cases"]))
        view = E2.materialize(self.spec, pins)
        self.assertTrue(all(not c["consumer_attempt_id"].startswith("PENDING") for c in view["cases"]))
        self.assertEqual(E2.rules_digest(self.spec), self.spec["spec_rules_sha256"])

    def test_pin_is_deterministic(self):
        log = self._log(_log_records(self.spec))
        self._run(log)
        first = self._pins_snapshot()
        self._run(log)
        self.assertEqual(self._pins_snapshot(), first)

    def test_check_mode_writes_nothing(self):
        before = self._pins_snapshot()
        self.assertEqual(self._run(self._log(_log_records(self.spec)), check=True)["status"], "VALID_NOT_WRITTEN")
        self.assertEqual(self._pins_snapshot(), before)

    def test_refusals_write_nothing(self):
        recs = _log_records(self.spec)
        cases = {
            "missing package": recs[:-1],
            "extra package": recs + [dict(recs[0], package_id="f" * 64)],
            "superseded attempt": [dict(r, attempt_id=SUPERSEDED) if i == 0 else r for i, r in enumerate(recs)],
            "source digest mismatch": [dict(r, source_manifest_sha256="0" * 64) if i == 0 else r for i, r in enumerate(recs)],
            "old head": _log_records(self.spec, revision="17437d0078a1b64e47f39c0cd757beeba9435180"),
            "not a commit": _log_records(self.spec, revision="xyz"),
            "mixed native": [dict(r, native_build="c" * 64) if i == 0 else r for i, r in enumerate(recs)],
            "placeholder image": [dict(r, image_id="PENDING_PUBLICATION") for r in recs],
            "placeholder projection id": [dict(r, projection_id="PENDING_PUBLICATION") if i == 0 else r
                                          for i, r in enumerate(recs)],
            "policy differs across cohort": [dict(r, projection_policy={"policy_schema": "other"}) if i == 0 else r
                                             for i, r in enumerate(recs)],
        }
        before = self._pins_snapshot()
        for name, records in cases.items():
            with self.subTest(name):
                with self.assertRaises(PC.PinRefused):
                    self._run(self._log(records, name=name.replace(" ", "_") + ".jsonl"))
                self.assertEqual(self._pins_snapshot(), before)

    def test_log_fields_are_exact(self):
        records = _log_records(self.spec)
        records[0].pop("image_id")
        with self.assertRaises(PC.PinRefused):
            self._run(self._log(records, name="badfields.jsonl"))

    def test_pinned_view_admits_with_isolation_records(self):
        self._run(self._log(_log_records(self.spec)))
        pins = E2.load_pins(self.spec, pins_path=self.dir / "cohort-pins-v2.json",
                            sha_path=self.dir / "cohort-pins-v2.sha256", log_path=self.dir / "cohort-publication-log-v2.jsonl")
        view = E2.materialize(self.spec, pins)
        recs = {c["case_key"]: {"attempt_id": c["consumer_attempt_id"], "package_id": c["package_id"],
                                "source_manifest_sha256": c["source_manifest"]["sha256"],
                                "consumer_revision": "a" * 40, "native_build": "b" * 64,
                                "isolation": {"image_id": "img-final", "docker_argv_sha256": "d" * 64,
                                              "probe_summary_sha256": "p" * 64, "probe_passed": True,
                                              "projection_id": c["projection_id"], "projection_policy": POLICY,
                                              "native_extension_sha256": "b" * 64}} for c in view["cases"]}
        self.assertEqual(E2.admit_cohort(view, recs, E2.load_supersession(LAKE))["status"], "ADMITTED")

    def test_pins_refused_when_log_is_altered_after_pinning(self):
        self._run(self._log(_log_records(self.spec)))
        (self.dir / "cohort-publication-log-v2.jsonl").write_bytes(b"{}\n")
        with self.assertRaises(E2.PinsRefused):
            E2.load_pins(self.spec, pins_path=self.dir / "cohort-pins-v2.json",
                         sha_path=self.dir / "cohort-pins-v2.sha256", log_path=self.dir / "cohort-publication-log-v2.jsonl")


if __name__ == "__main__":
    unittest.main()
