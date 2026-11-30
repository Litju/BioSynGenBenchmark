"""RES-908 v2 evaluator tests: references, admission, spec custody, protected gate and custody (synthetic
fixtures in a temp lake only), Phase B comparisons on synthetic data, publication readback, and v1 preservation."""

import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
from fractions import Fraction as F  # noqa: E402

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import references as R  # noqa: E402
from evaluation.res908 import references_v2 as V  # noqa: E402

RES908 = REPO / "evaluation" / "res908"
LAKE = Path(E2.LAKE_ROOT_DEFAULT)
V1_FILE_SHA = "b1456f47d518fd4faedfbaf227405e23d3eeec077d2bab4419b76c7f63365239"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class V1Preserved(unittest.TestCase):
    def test_v1_spec_file_and_hash_unchanged(self):
        self.assertEqual(_sha((RES908 / "spec-v1.json").read_bytes()), V1_FILE_SHA)
        self.assertEqual((RES908 / "spec-v1.sha256").read_text().split()[0], E.load_spec()["spec_sha256"])


class Identity(unittest.TestCase):
    def test_matches_numpy_little_endian_definition(self):
        values = [0.0, -0.0, 1.5, -2.25e-300, 1e308, 3.141592653589793]
        self.assertEqual(V.canonical_binary64_bytes(values), np.asarray(values, dtype="<f8").tobytes(order="C"))
        self.assertEqual(V.canonical_binary64_sha256(values),
                         _sha(np.asarray(values, dtype="<f8").tobytes(order="C")))

    def test_rejects_non_real(self):
        with self.assertRaises(TypeError):
            V.canonical_binary64_bytes([True])
        with self.assertRaises(TypeError):
            V.canonical_binary64_bytes([1 + 2j])

    def test_sample_identity_gaps(self):
        rec = V.sample_identity_record([0, 1, 2, 4], [0.0, 0.001, 0.002, 0.004], {"a": [1.0, 2.0, 3.0, 4.0]})
        self.assertEqual((rec["sample_index_first"], rec["sample_index_last"], rec["sample_count"]), (0, 4, 4))
        self.assertEqual(rec["gap_count"], 1)
        self.assertTrue(rec["strictly_increasing"])


class ClockA(unittest.TestCase):
    def setUp(self):
        self.x = [F(0), F(1), F(2), F(3)]
        self.y = [F(5), F(7), F(9), F(11)]  # y = 5 + 2x exactly on the fit and held-out edges

    def test_endpoint_nominal_exact(self):
        alpha, beta = V.clock_nominal_from_endpoints(self.x, self.y)
        self.assertEqual((alpha, beta), (F(5), F(2)))

    def test_b_fit_zero_when_polygon_is_nominal(self):
        nominal = (F(5), F(2))
        self.assertEqual(V.clock_b_fit([(F(5), F(2))], nominal, F(10, 3)), 0)

    def test_b_fit_window_ends(self):
        nominal = (F(5), F(2))
        verts = [(F(5), F(2)), (F(5) + F(1, 100), F(2))]
        self.assertEqual(V.clock_b_fit_window(verts, nominal, F(0), F(3)), F(1, 100))

    def test_binary64_one_sided(self):
        exact = F(1, 3)
        up = float(exact)
        if F(up) < exact:
            up = math.nextafter(up, math.inf)
        self.assertTrue(V.binary64_upper_ok(up, exact))
        self.assertFalse(V.binary64_upper_ok(float(exact) - 1e-6, exact))
        self.assertTrue(V.binary64_lower_ok(-1e-12, F(-1e-12)))
        self.assertFalse(V.binary64_interval_contains(0.5, 0.6, F(0), F(1)))
        self.assertTrue(V.binary64_interval_contains(-0.1, 1.1, F(0), F(1)))


class CableV2(unittest.TestCase):
    def test_clamp_domain(self):
        w = F("0.000505")
        self.assertEqual(V.cable_angle_domain(F("-0.0001"), w), (True, True))
        self.assertEqual(V.cable_angle_domain(F("-0.01"), w), (True, False))
        self.assertEqual(V.cable_angle_domain(F("1.0"), w), (False, True))

    def test_clamped_nominal_zero_identity_and_clamp(self):
        readings = [F("1.0"), F("0.9"), F("1.0")]
        thetas = [F("0.0"), F("-0.0002"), F("0.0")]
        out = V.cable_nominal_clamped_polar_v1(readings, thetas)
        self.assertEqual(out[0], 0)
        self.assertLess(abs(out[1] - F("-0.1")), F(1, 10 ** 12))  # clamp(-0.0002)=0 gives cos 1, so 0.9 - 1.0

    def test_interval_v2_is_wider_than_producer_model_and_zero_sample_exact(self):
        readings, thetas = [F("0.2"), F("0.3")], [F("0.4"), F("0.5")]
        q, w = F("0.0001"), F("0.000505")
        dz = V.cable_displacement_interval_v2(readings, thetas, q, w)
        self.assertEqual(dz[0], (0, 0))
        lo_v2, hi_v2 = V.cable_height_interval_v2(readings[1], q, thetas[1], w)
        lo_v1, hi_v1 = R.cable_height_interval(readings[1], q, thetas[1], w)
        self.assertLessEqual(lo_v2, lo_v1)
        self.assertGreaterEqual(hi_v2, hi_v1)


class ForceThresholds(unittest.TestCase):
    def test_monte_carlo_producer_model_respects_thresholds(self):
        # Producer model: reference r_k (noiseless, same instants), noise N(0, sigma^2) per sample and channel
        # after the filter, then ADC round-to-nearest with step s. Thresholds must hold with high coverage.
        rng = random.Random(7)
        n, sigma, step = 400, 0.15, 5000 / 32768
        ref = [rng.uniform(-900, 900) for _ in range(n)]
        misses = {"mean": 0, "peak": 0}
        trials = 300
        for _ in range(trials):
            obs = [round((r + rng.gauss(0, sigma)) / step) * step for r in ref]
            mean_err = abs(sum(obs) / n - sum(ref) / n)
            peak_err = abs(max(abs(v) for v in obs) - max(abs(v) for v in ref))
            misses["mean"] += mean_err > V.force_mean_threshold(sigma, n, step)
            misses["peak"] += peak_err > V.force_peak_threshold(sigma, n, step)
        self.assertEqual(misses, {"mean": 0, "peak": 0})

    def test_total_threshold_uses_two_quantization_steps(self):
        self.assertGreater(V.force_mean_threshold(0.15, 100, 0.2, total=True), V.force_mean_threshold(0.15, 100, 0.2))

    def test_integral_threshold_matches_weights(self):
        t = [0.0, 0.001, 0.002, 0.003]
        w = V.trapezoid_weights(t)
        self.assertAlmostEqual(float(sum(w)), 0.003, places=12)
        self.assertGreater(V.force_integral_threshold(0.15, w, 0.15), 0)

    def test_planar_sigma_needs_protected_scale(self):
        with self.assertRaises(ValueError):
            V.force_channel_sigma(planar_noise_sd=(0.8, 1.5, 0.15))
        self.assertAlmostEqual(V.force_channel_sigma(planar_noise_sd=(0.8, 1.5, 0.15), planar_scale=2.0), 3.0)


class RefusalTable(unittest.TestCase):
    def test_exact_match_and_both_failure_directions(self):
        exp = V.refusal_expectation(spatial=True)
        self.assertEqual(V.compare_refusals(exp, exp)["status"], "PASS")
        self.assertEqual(V.compare_refusals(exp - {("SCOPE_NOT_ADMITTED", "POWER")}, exp)["status"], "FAIL")
        self.assertEqual(V.compare_refusals(exp | {("X", "Y")}, exp)["status"], "FAIL")

    def test_all_eight_scopes_required(self):
        exp = V.refusal_expectation()
        for scope in V.COMMON_SCOPES:
            self.assertIn(("SCOPE_NOT_ADMITTED", scope), exp)
        self.assertIn(("MECHANICAL_OBSERVABILITY_INSUFFICIENT", "SYSTEM_MECHANICS"), exp)

    def test_slack_correspondence_is_explicit(self):
        self.assertEqual(V.SLACK_CODE_CORRESPONDENCE["producer_code"], "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED")
        self.assertEqual(V.SLACK_CODE_CORRESPONDENCE["product_code"], "CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED")


class SpecCustody(unittest.TestCase):
    def test_committed_spec_loads(self):
        spec, file_sha = E2.load_spec_v2()
        self.assertEqual(spec["schema"], "RES908-EVALUATION-SPEC-2.0")
        self.assertEqual(spec["derived_from"]["spec_sha256"], E.load_spec()["spec_sha256"])
        self.assertEqual(len(spec["cases"]), 8)
        self.assertEqual(spec["consumer"]["pin_status"], "UNPINNED_PENDING_PUBLICATION")
        for case in spec["cases"]:
            self.assertTrue(case["consumer_attempt_id"].startswith("PENDING_PUBLICATION:"))
            self.assertIn(["SCOPE_NOT_ADMITTED", "COUPLED_MECHANICS"], case["expected_refusals"])

    def test_tampered_spec_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            spec = json.loads((RES908 / "spec-v2.json").read_bytes())
            spec["claim_ceiling"] = "C2"
            (tmp / "s.json").write_bytes(E.canonical_bytes(spec))
            shutil.copy(RES908 / "spec-v2.sha256", tmp / "h.sha256")
            with self.assertRaises(E.SpecIntegrityError):
                E2.load_spec_v2(tmp / "s.json", tmp / "h.sha256")


class ProtectedGate(unittest.TestCase):
    def setUp(self):
        self.spec, self.file_sha = E2.load_spec_v2()
        self.sha = self.spec["spec_sha256"]

    def test_refused_without_flags(self):
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ={}, expected_sha256=self.sha)

    def test_refused_when_frozen_sha_differs(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": "0" * 64}
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256=self.sha)

    def test_refused_when_expected_hash_differs(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": self.sha}
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256="1" * 64)

    def test_passes_only_with_all_three(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": self.sha}
        self.assertEqual(E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256=self.sha)["gate"],
                         "PASSED")


def _make_protected_lake(root, package_id, reference_doc, *, tamper=None, catalog_package=None, gz=False,
                         roles=("truth-reference",)):
    """Synthetic protected custody: index -> catalog -> objects, all SHA-256 pinned."""
    objects = root / "protected/objects/sha256"
    refs = root / "protected/references"
    refs.mkdir(parents=True, exist_ok=True)

    def put(data):
        sha = _sha(data)
        path = objects / sha[:2] / sha
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return sha, len(data)

    raw = json.dumps(reference_doc, sort_keys=True).encode("ascii")
    media = "application/json"
    if gz:
        raw, media = gzip.compress(raw), "application/gzip"
    sha, size = put(raw)
    if tamper:
        (objects / sha[:2] / sha).write_bytes(tamper(raw))
    catalog = {"kind": "ProtectedReferenceCatalog", "package_id": catalog_package or package_id,
               "producer_revision": "9732c84",
               "files": [{"role": role, "original_relative_path": f"{role}.json", "sha256": sha,
                          "bytes": size, "media_type": media} for role in roles]}
    cat_bytes = E.canonical_bytes(catalog)
    cat_sha, _ = put(cat_bytes)
    (refs / f"{package_id}.json").write_bytes(E.canonical_bytes(
        {"kind": "ProtectedReferenceIndex", "package_id": package_id, "catalog_sha256": cat_sha}))
    return cat_sha


def _normalized(n=5):
    times = [0.001 * k for k in range(n)]
    return {"kind": E2.NORMALIZED_REFERENCE_KIND,
            "clocks": {"lpt": {"offset_s": 0.0, "drift_ppm": 0.0}, "force": {"offset_s": 0.0, "drift_ppm": 0.0}},
            "force_true_sample_times_s": times,
            "force_reference": {"left": [1.0] * n, "right": [2.0] * n},
            "force_noise_sd_n": {"left": 0.15, "right": 0.15},
            "cable_true_dz_m": [0.0] * n, "release_time_s": 0.0035}


class ProtectedCustody(unittest.TestCase):
    PKG = "a" * 64

    def test_loads_by_role_and_parses_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat = _make_protected_lake(Path(tmp), self.PKG, _normalized(),
                                       roles=("truth-reference", "truth-checksums"))
            loaded = E2.load_protected_reference(Path(tmp), self.PKG, kind="SPATIAL_HOLD")
            self.assertEqual(loaded["catalog_sha256"], cat)
            self.assertEqual(loaded["producer_revision"], "9732c84")
            self.assertEqual(E2.truth_reference_document(loaded)["kind"], E2.NORMALIZED_REFERENCE_KIND)

    def test_gz_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_protected_lake(Path(tmp), self.PKG, _normalized(), gz=True)
            doc = E2.truth_reference_document(E2.load_protected_reference(Path(tmp), self.PKG))
            self.assertEqual(doc["kind"], E2.NORMALIZED_REFERENCE_KIND)

    def test_missing_required_role_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_protected_lake(Path(tmp), self.PKG, _normalized(), roles=("truth-reference",))
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), self.PKG, kind="PLANAR_CABLE_TAUT")

    def test_tampered_object_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_protected_lake(Path(tmp), self.PKG, _normalized(), tamper=lambda b: b + b" ")
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), self.PKG)

    def test_package_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_protected_lake(Path(tmp), self.PKG, _normalized(), catalog_package="b" * 64)
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), self.PKG)

    def test_missing_index_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), self.PKG)

    def test_incomplete_normalized_document_refused(self):
        bad = _normalized()
        del bad["clocks"]
        with self.assertRaises(E2.ProtectedReferenceIncomplete):
            E2.normalized_from_document(bad)


class PhaseBComparisons(unittest.TestCase):
    def test_clock_containment_pass_and_fail(self):
        clocks = {"lpt": {"offset_s": 0.0, "drift_ppm": 0.0}, "force": {"offset_s": 0.0, "drift_ppm": 0.0}}
        nominal = {"nominal_alpha": "0/1", "nominal_beta": "1/1"}
        ok = E2.clock_containment_b(nominal, 1e-6, [0.0, 0.5, 1.0], clocks)
        bad = E2.clock_containment_b(nominal, 1e-6, [0.0, 0.5, 1.0],
                                     {"lpt": clocks["lpt"], "force": {"offset_s": 0.01, "drift_ppm": 0.0}})
        self.assertEqual((ok["status"], bad["status"]), ("PASS", "FAIL"))

    def test_force_stats_statistical(self):
        n = 50
        ref = {"left": [10.0] * n, "right": [20.0] * n}
        times = [0.001 * k for k in range(n)]
        sigma = {"left": 0.15, "right": 0.15}
        step = 5000 / 32768
        good = {"left": {"mean": 10.0, "peak": 10.0, "integral": None},
                "right": {"mean": 20.0, "peak": 20.0, "integral": None},
                "total": {"mean": 30.0, "peak": None, "integral": None}}
        out = E2.force_stats_b(good, ref, times, sigma, step)
        self.assertEqual(out["left"]["mean"]["status"], "PASS")
        self.assertEqual(out["left"]["integral"]["status"], "NOT_EMITTED")
        bad = {"left": {"mean": 11.0, "peak": 10.0, "integral": None}, "right": {}, "total": {}}
        self.assertEqual(E2.force_stats_b(bad, ref, times, sigma, step)["left"]["mean"]["status"], "FAIL")
        self.assertTrue(out["left"]["mean"]["statistical"])

    def test_cable_containment_fraction_and_prerelease_window(self):
        intervals = [(0.0, 0.0), (-0.1, 0.1), (0.5, 0.6)]
        truth = [0.0, 0.0, 0.0]
        full = E2.cable_containment_b(intervals, truth)
        self.assertEqual(full["status"], "FAIL")
        self.assertAlmostEqual(full["containment_fraction"], 2 / 3)
        window = V.select_prerelease_window([0.0, 0.5, 1.0], 0.75)
        self.assertEqual(window, [0, 1])
        self.assertEqual(E2.cable_containment_b(intervals, truth, window=window)["status"], "PASS")
        with self.assertRaises(ValueError):  # times are not monotone, so the pre-release set is not a prefix
            V.select_prerelease_window([0.0, 1.0, 0.5], 0.75)


class Publication(unittest.TestCase):
    def test_readback_compares_bytes(self):
        spec_bytes = (RES908 / "spec-v2.json").read_bytes()
        outcomes = b'{"phase":"B"}\n'
        receipt = E2.build_evaluation_receipt(execution_id="res908v2-test", spec_file_sha256=_sha(spec_bytes),
                                              result_bundle_sha256="c" * 64, catalog_sha256="d" * 64,
                                              outcomes_bytes=outcomes, disposition="PROTECTED_PHASE_COMPLETED")
        receipt_bytes = E.canonical_bytes(receipt)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def put(data):
                sha = _sha(data)
                p = root / "protected/objects/sha256" / sha[:2] / sha
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
                return sha

            manifest = put(receipt_bytes)
            put(spec_bytes)
            put(outcomes)
            pub_dir = root / "evaluations/protected"
            pub_dir.mkdir(parents=True)
            (pub_dir / "res908v2-test.json").write_bytes(E.canonical_bytes(
                {"kind": "PublicationReceipt", "publication_id": "res908v2-test", "manifest": manifest,
                 "zone": "evaluations-protected", "schema_version": "1.0"}))
            result = E2.readback_evaluation(root, "res908v2-test", receipt_bytes, spec_bytes, outcomes)
            self.assertEqual(result["status"], "READBACK_VERIFIED")
            with self.assertRaises(RuntimeError):
                E2.readback_evaluation(root, "res908v2-test", receipt_bytes, spec_bytes, b"other")


OLD_ATTEMPTS = {  # the v1-era 17437d00 attempts present in the lake (not the final cohort)
    "827b4359": "plate2bar-68b937d411bd-17437d00-2a86e2946802",
    "9f0b6d0a": "plate2bar-775d6ccc9310-17437d00-a6c7d469f24f",
    "bce24d2c": "plate2bar-1bafa0c37939-17437d00-7c23481943e1",
    "bd2bd8c0": "plate2bar-6b9df927a286-17437d00-bcd7fb8870e8",
    "ea5349b7": "plate2bar-e226e5f3ab4e-17437d00-28b356818851",
    "bff17ec3": "plate2bar-e80210d1da95-17437d00-041ca2e1e01b",
    "19759f46": "plate2bar-bf0047ed8081-17437d00-4b59fa6017c3",
    "02b17a33": "plate2bar-73ce66cf8b20-17437d00-073a1e0b11b9",
}


def _pinned_spec(spec, iso=True):
    """In-memory pinned copy of the spec for admission tests (no file is written)."""
    import copy
    out = copy.deepcopy(spec)
    for case in out["cases"]:
        case["consumer_attempt_id"] = "plate2bar-" + case["package_id"][:12] + "-new-0001"
    out["consumer"].update(consumer_revision="r" * 40, native_build="n" * 64, image_id="img-1",
                           projection_id="P2B-CONSUMER-PROJECTION-1.2", projection_policy="pol-1")
    return out


class Admission(unittest.TestCase):
    ISO = {"image_id": "img-1", "docker_argv_sha256": "d" * 64, "probe_summary_sha256": "p" * 64,
           "probe_passed": True, "projection_id": "P2B-CONSUMER-PROJECTION-1.2", "projection_policy": "pol-1"}

    def _records(self, spec, iso=None):
        recs = {}
        for c in spec["cases"]:
            recs[c["case_key"]] = {"attempt_id": c["consumer_attempt_id"], "package_id": c["package_id"],
                                   "source_manifest_sha256": c["source_manifest"]["sha256"],
                                   "consumer_revision": "r" * 40, "native_build": "n" * 64,
                                   "isolation": None if iso is None else dict(iso, native_extension_sha256="n" * 64)}
        return recs

    def test_placeholder_spec_refused_before_any_bundle(self):
        spec, _ = E2.load_spec_v2()
        result = E2.admit_cohort(spec, {}, {})
        self.assertEqual(result["status"], "REFUSED_ADMISSION")
        self.assertTrue(any("placeholder" in r for r in result["reasons"]))
        self.assertEqual(E2.run_observation_domain_v2(spec, LAKE, None)["admission"]["status"], "REFUSED_ADMISSION")

    def test_isolation_required_and_complete(self):
        spec = _pinned_spec(E2.load_spec_v2()[0])
        self.assertEqual(E2.admit_cohort(spec, self._records(spec), {})["status"], "REFUSED_ADMISSION")
        result = E2.admit_cohort(spec, self._records(spec, self.ISO), {})
        self.assertEqual(result["status"], "ADMITTED", result["reasons"])
        bad = dict(self.ISO, probe_passed=False)
        self.assertEqual(E2.admit_cohort(spec, self._records(spec, bad), {})["status"], "REFUSED_ADMISSION")
        missing_key = {k: v for k, v in self.ISO.items() if k != "image_id"}
        self.assertEqual(E2.admit_cohort(spec, self._records(spec, missing_key), {})["status"], "REFUSED_ADMISSION")

    def test_pinned_revision_and_image_must_match(self):
        spec = _pinned_spec(E2.load_spec_v2()[0])
        recs = self._records(spec, self.ISO)
        recs[spec["cases"][0]["case_key"]]["consumer_revision"] = "z" * 40
        self.assertEqual(E2.admit_cohort(spec, recs, {})["status"], "REFUSED_ADMISSION")

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_v1_era_bundles_refused_for_missing_isolation_json(self):
        spec, _ = E2.load_spec_v2()
        import copy
        old = copy.deepcopy(spec)
        for case in old["cases"]:
            case["consumer_attempt_id"] = OLD_ATTEMPTS[case["case_key"].split("_")[-1]]
        old["consumer"].update(consumer_revision="17437d0078a1b64e47f39c0cd757beeba9435180",
                               native_build="x", image_id="x", projection_id="x", projection_policy="x")
        adapter = E2.ConsumerAdapterV2({c["case_key"]: c["consumer_attempt_id"] for c in old["cases"]},
                                       {c["case_key"]: 1 for c in old["cases"]})
        records = {c["case_key"]: adapter.admission_record(c["case_key"]) for c in old["cases"]}
        result = E2.admit_cohort(old, records, E2.load_supersession(LAKE))
        self.assertEqual(result["status"], "REFUSED_ADMISSION")
        self.assertTrue(any("isolation.json absent" in r for r in result["reasons"]))


if __name__ == "__main__":
    unittest.main()
