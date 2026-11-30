"""RES-908 end-to-end custody tests (review BL-1, MA-2, MA-3, minors a to e).

The integration test builds a steward-shaped protected store from a real producer export_case run in a temp
directory (catalog paths TRUTH/<case>/<file>), then runs the real loader and the real normalizer. No protected
lake path is read.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from biosyngen.i2.paired_export import export_case  # noqa: E402  (producer writer, synthetic inputs only)
from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import run_phase_b_v2 as PB  # noqa: E402
from evaluation.res908 import truth_normalizer as TN  # noqa: E402

PKG = "c" * 64
PRODUCER_REVISION = "9732c84e1737e5e52ec436799a31c439324770e0"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _steward_store(root, case_id, truth_dir, manifest_bytes, roles):
    """Write objects and index in the steward layout. roles: [(role, file name, media type)]."""
    objects = root / "protected/objects/sha256"
    refs = root / "protected/references"
    refs.mkdir(parents=True, exist_ok=True)

    def put(data):
        sha = _sha(data)
        p = objects / sha[:2] / sha
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return sha, len(data)

    files = []
    for role, name, media in roles:
        data = (truth_dir / name).read_bytes()
        sha, size = put(data)
        files.append({"role": role, "original_relative_path": f"TRUTH/{case_id}/{name}", "sha256": sha,
                      "bytes": size, "media_type": media})
    catalog = {"kind": "ProtectedReferenceCatalog", "package_id": PKG, "case_id": case_id,
               "acquisition_id": "acq-test", "source_manifest_sha256": _sha(manifest_bytes),
               "generation_receipt_sha256": "e" * 64, "producer_revision": PRODUCER_REVISION, "files": files}
    cat_sha, _ = put(E.canonical_bytes(catalog))
    (refs / f"{PKG}.json").write_bytes(E.canonical_bytes(
        {"kind": "ProtectedReferenceIndex", "package_id": PKG, "catalog_sha256": cat_sha}))
    return {"case_id": case_id, "acquisition_id": "acq-test", "source_manifest_sha256": _sha(manifest_bytes),
            "generation_receipt_sha256": "e" * 64, "producer_revision": PRODUCER_REVISION}


class StewardShapedIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        export_case(self.root, protocol="guided_vertical", seed=1, case_id="trial")
        self.truth = self.root / "TRUTH" / "trial"
        self.manifest = (self.root / "SOURCE" / "trial" / "manifest.json").read_bytes()
        self.roles = [("truth-checksums", "checksums.sha256", "text/plain"),
                      ("truth-reference", "reference.json", "application/json"),
                      ("truth-support-intervals", "support_intervals.csv", "text/csv")]

    def tearDown(self):
        self.tmp.cleanup()

    def test_real_export_loads_binds_and_normalizes(self):
        expected = _steward_store(self.root, "trial", self.truth, self.manifest, self.roles)
        loaded = E2.load_protected_reference(self.root, PKG, "PLANAR_CONSTRAINED_GUIDE", expected)
        norm = E2.normalize_writer_document("PLANAR_CONSTRAINED_GUIDE", loaded, self.manifest, "trial")
        self.assertEqual(norm["comparability"]["CLOCK_CONTAINMENT_B"], TN.COMPARABLE)
        self.assertEqual(norm["normalizer"]["version"], "1.1")
        self.assertEqual(sorted(norm["checksum_check"]["checked_files"]), ["reference.json", "support_intervals.csv"])

    def test_wrong_acquisition_binding_refused_before_normalization(self):
        expected = _steward_store(self.root, "trial", self.truth, self.manifest, self.roles)
        expected["acquisition_id"] = "some-other-acquisition"
        with self.assertRaises(E2.ProtectedReferenceRefused):
            E2.load_protected_reference(self.root, PKG, "PLANAR_CONSTRAINED_GUIDE", expected)

    def test_wrong_case_path_refused_by_normalizer(self):
        expected = _steward_store(self.root, "trial", self.truth, self.manifest, self.roles)
        loaded = E2.load_protected_reference(self.root, PKG, "PLANAR_CONSTRAINED_GUIDE", expected)
        with self.assertRaises(E2.ProtectedReferenceIncomplete):
            E2.normalize_writer_document("PLANAR_CONSTRAINED_GUIDE", loaded, self.manifest, "other-case")

    def test_source_manifest_binding_refused_when_wrong(self):
        expected = _steward_store(self.root, "trial", self.truth, self.manifest, self.roles)
        loaded = E2.load_protected_reference(self.root, PKG, "PLANAR_CONSTRAINED_GUIDE", expected)
        with self.assertRaises(E2.ProtectedReferenceIncomplete):
            E2.normalize_writer_document("PLANAR_CONSTRAINED_GUIDE", loaded, self.manifest + b" ", "trial")


class OutputCustody(unittest.TestCase):
    def test_protected_run_directory_is_git_ignored(self):
        probe = PB.PROTECTED_RUN / "phase-b-outcomes-v2.json"
        rc = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", str(probe)]).returncode
        self.assertEqual(rc, 0, "protected outputs must be git-ignored")

    def test_committed_summary_is_not_ignored(self):
        rc = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", str(PB.SUMMARY_PATH)]).returncode
        self.assertNotEqual(rc, 0)

    def test_summary_contains_no_float_values(self):
        spec, _ = E2.load_spec_v2()
        pins = {"cases": [{"case_key": c["case_key"], "package_id": c["package_id"],
                           "consumer_attempt_id": "plate2bar-x", "source_manifest_sha256": "0" * 64}
                          for c in spec["cases"]]}
        outcomes = {"rules_sha256": "r", "pins_sha256": "p", "producer_binding": {"status": "BOUND"},
                    "admission": {"status": "ADMITTED"}, "cases": {}}
        for c in spec["cases"]:
            outcomes["cases"][c["case_key"]] = {
                "catalog_sha256": "d" * 64, "a_rows": [], "verdict_name": "PROTECTED_CASE_FAIL",
                "b_rows": {"CLOCK_CONTAINMENT_B": {"status": "FAIL", "max_error_s": 1.23e-7, "margin_s": -4.5e-9}},
                "verdict": {"verdict": "FAIL", "applicable_rows": 1, "not_pass": ["CLOCK_CONTAINMENT_B:FAIL"],
                            "limitations": []}}
        summary = PB.public_summary(spec, pins, outcomes)

        def walk(x):
            if isinstance(x, float):
                raise AssertionError(f"float in public summary: {x}")
            if isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(summary)
        self.assertEqual(summary["counts"], {"FAIL": 8})


class TypedEdgeCases(unittest.TestCase):
    class _Adapter:
        def __init__(self, nominal, intervals, emitted=True):
            self._nominal, self._intervals, self._emitted = nominal, intervals, emitted

        def cable_payload_emitted(self, key):
            return self._emitted

        def cable_refusal_code(self, key):
            return None

        def cable_nominal(self, key):
            return self._nominal

        def cable_intervals(self, key):
            return self._intervals

    def test_theta_outside_uncertainty_domain_is_a_typed_fail(self):
        case = {"case_key": "taut_x"}
        angle = {"encoder_length_m": [1.0, 1.0], "inclination_rad": [0.1, -0.5], "slack": [False, False]}
        rows = E2._cable_a_v2(case, self._Adapter([0, 0], [(0, 0), (0, 0)]), angle, 1e-4, 5e-4)
        self.assertEqual(rows[0]["status"], "FAIL")
        self.assertEqual(rows[0]["reason"], "inclination outside the uncertainty domain")

    def test_payload_not_emitted_is_typed_not_an_exception(self):
        class Missing(self._Adapter):
            def cable_payload_emitted(self, key):
                raise E.NotEmitted("no cable projection")
        rows = E2._cable_a_v2({"case_key": "x"}, Missing([], []), {"encoder_length_m": [1.0], "inclination_rad": [0.1],
                                                                   "slack": [False]}, 1e-4, 5e-4)
        self.assertEqual({r["status"] for r in rows}, {"NOT_EMITTED"})

    def test_saturation_declaration_blocks_force_rows(self):
        adc_step, saturation = TN.adc_declaration("SPATIAL_HOLD", {"force": {"adc_step_n": 0.1, "saturation_indices": [3]}})
        self.assertEqual(saturation, [3])

    def test_family_wise_mean_threshold_uses_the_family_z(self):
        from evaluation.res908 import references_v2 as V
        n, sigma, step = 100, 0.15, 0.1
        expected = V.Z_FAMILY * sigma / (n ** 0.5) + step / 2
        self.assertAlmostEqual(V.force_mean_threshold(sigma, n, step), expected)


if __name__ == "__main__":
    unittest.main()
