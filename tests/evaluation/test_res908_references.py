"""RES-908 observation-domain references, evaluator gate and lake-backed checks (unittest)."""

import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import references as R  # noqa: E402
from fractions import Fraction as F  # noqa: E402

LAKE = Path("E:/Data/Lake/Biomechanics")
LAKE_PRESENT = (LAKE / "source/objects/sha256").is_dir()
SPEC_DIR = REPO / "evaluation/res908"


class ClockIdentificationTests(unittest.TestCase):
    def setUp(self):
        self.alpha0, self.beta0, self.bound = 0.00021, 1.00003, 2e-6
        self.x = [0.0, 1.9, 4.2, 6.0]
        deltas = [1e-6, -1e-6, 5e-7, -5e-7]
        self.y = [self.alpha0 + self.beta0 * x + d for x, d in zip(self.x, deltas)]

    def test_synthetic_affine_admitted_and_truth_inside_polygon(self):
        ident = R.affine_identification(self.x, self.y, self.bound)
        self.assertEqual(ident["status"], "ADMITTED")
        self.assertTrue(ident["held_out_feasible"])
        self.assertTrue(R.affine_membership(ident, self.alpha0, self.beta0, slack=1e-15))
        self.assertTrue(R.BETA_MIN <= ident["centre"][1] <= R.BETA_MAX)
        self.assertGreaterEqual(float(R.clock_envelope(ident, 3.0)), 0.0)

    def test_fit_edge_inconsistency_is_refused(self):
        y = list(self.y)
        y[3] += 0.5
        ident = R.affine_identification(self.x, y, self.bound)
        self.assertEqual(ident["status"], "REFUSED_FIT_INFEASIBLE")

    def test_held_out_inconsistency_is_refused(self):
        y = list(self.y)
        y[1] += 0.3
        ident = R.affine_identification(self.x, y, self.bound)
        self.assertEqual(ident["status"], "REFUSED_HELD_OUT_INFEASIBLE")

    def test_envelope_about_own_centre_bounds_every_vertex(self):
        ident = R.affine_identification(self.x, self.y, self.bound)
        from fractions import Fraction
        x = Fraction(2)
        env = R.clock_envelope(ident, x)
        ac, bc = ident["centre"]
        for a, b in ident["vertices"]:
            self.assertLessEqual(abs((a - ac) + (b - bc) * x), env)
        self.assertGreater(float(env), 0.0)


class ForceStatisticsTests(unittest.TestCase):
    def test_exact_mean_peak_and_trapezoid_on_known_arrays(self):
        times = [0.0, 0.001, 0.002]
        left = [1.0, 2.0, 3.0]
        right = [0.0, 0.0, 0.0]
        stats = R.force_statistics(times, left, right, range(3))
        total = stats["total"]
        self.assertEqual(total["mean"], 2)
        self.assertEqual(total["peak"], 3)
        ok, diff = R.within(2.0, total["mean"], total["tol_mean"])
        self.assertTrue(ok)
        self.assertFalse(R.within(2.0001, total["mean"], total["tol_mean"])[0])
        ok_i, _ = R.within(0.004, total["integral"], total["tol_integral"])
        self.assertTrue(ok_i)
        self.assertFalse(R.within(0.0041, total["integral"], total["tol_integral"])[0])

    def test_window_must_be_increasing(self):
        with self.assertRaises(ValueError):
            R.force_statistics([0.0, 0.001], [1.0, 2.0], [0.0, 0.0], [1, 0])


class CableReferenceTests(unittest.TestCase):
    def test_cos_enclosure_contains_math_cos_and_is_tight(self):
        rng = random.Random(7)
        for _ in range(50):
            theta = rng.uniform(-4.0, 4.0)
            lo, hi = R.cos_enclosure(theta)
            self.assertLessEqual(float(lo), math.cos(theta) + 1e-15)
            self.assertGreaterEqual(float(hi), math.cos(theta) - 1e-15)
            self.assertLess(float(hi - lo), 2.0 ** -78)

    def test_cos_range_includes_extrema_at_multiples_of_pi(self):
        lo, hi = R.cos_range(-0.1, 0.2)
        self.assertGreaterEqual(float(hi), 1 - 1e-15)
        lo2, _ = R.cos_range(3.0, 3.3)
        self.assertLessEqual(float(lo2), -1 + 1e-15)

    def test_nominal_projection_matches_float_formula(self):
        dz = R.cable_nominal_displacement(1.5, 0.3, 1.2, 0.2)
        expected = 1.5 * math.cos(0.3) - 1.2 * math.cos(0.2)
        self.assertLess(abs(float(dz) - expected), 1e-14)
        self.assertLessEqual(abs(float(dz) - expected), float(R.cable_nominal_tolerance(1.5, 1.2, dz)))

    def test_interval_contains_every_true_projection_in_the_model_box(self):
        rng = random.Random(11)
        quantum, theta_err = 1e-4, 0.000505
        for _ in range(40):
            reading_i, theta_i = rng.uniform(0.2, 1.6), rng.uniform(0.0, 0.6)
            reading_0, theta_0 = rng.uniform(0.2, 1.6), rng.uniform(0.0, 0.6)
            lo, hi = R.cable_displacement_interval(reading_i, theta_i, reading_0, theta_0, quantum, theta_err)
            true_l_i = reading_i + rng.uniform(0, quantum)
            true_l_0 = reading_0 + rng.uniform(0, quantum)
            true_t_i = theta_i + rng.uniform(-theta_err, theta_err)
            true_t_0 = theta_0 + rng.uniform(-theta_err, theta_err)
            true_dz = true_l_i * math.cos(true_t_i) - true_l_0 * math.cos(true_t_0)
            self.assertLessEqual(float(lo) - 1e-14, true_dz)
            self.assertLessEqual(true_dz, float(hi) + 1e-14)

    def test_zero_uncertainty_collapses_interval_to_nominal(self):
        lo, hi = R.cable_displacement_interval(1.5, 0.3, 1.2, 0.2, 0.0, 0.0)
        nominal = R.cable_nominal_displacement(1.5, 0.3, 1.2, 0.2)
        self.assertLess(abs(float(hi - lo)), 2.0 ** -70)
        self.assertLess(abs(float((lo + hi) / 2 - nominal)), 2.0 ** -70)


class StatisticalThresholdTests(unittest.TestCase):
    def test_force_thresholds_match_documented_formulas(self):
        sigma_eff = 0.15 / math.sqrt(0.2)
        self.assertAlmostEqual(R.sigma_effective(), sigma_eff)
        self.assertAlmostEqual(R.b_force_mean_tolerance(2000), 4 * sigma_eff / math.sqrt(2000) + 0.152587890625 / 2)
        self.assertGreater(R.b_force_peak_tolerance(2000), R.b_force_peak_tolerance(10))
        times = [k * 0.001 for k in range(2001)]
        self.assertGreater(R.b_force_integral_tolerance(times), 0.0)


class EvaluatorGateTests(unittest.TestCase):
    def test_committed_spec_verifies(self):
        spec = E.load_spec()
        self.assertEqual(spec["schema"], "RES908-EVALUATION-SPEC-1.0")
        self.assertEqual(len(spec["cases"]), 8)
        self.assertEqual(len(spec["consumer"]["superseded_attempts_excluded"]), 5)
        self.assertEqual(spec["comparison_classes"]["C"]["status"], "NOT_PERFORMED")

    def test_tampered_spec_is_refused(self):
        spec = json.loads((SPEC_DIR / "spec-v1.json").read_text(encoding="utf-8"))
        spec["claim_ceiling"] = "C2"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec-v1.json"
            path.write_bytes(E.canonical_bytes(spec))
            with self.assertRaises(E.SpecIntegrityError):
                E.load_spec(path, SPEC_DIR / "spec-v1.sha256")

    def test_protected_phase_refused_without_flag(self):
        spec = E.load_spec()
        with self.assertRaises(E.ProtectedPhaseRefused):
            E.run_protected_conformance(spec, LAKE, LAKE, E.ConsumerResultAdapter(),
                                        expected_sha256=spec["spec_sha256"], environ={})

    def test_protected_phase_refused_with_wrong_or_missing_hash(self):
        spec = E.load_spec()
        env = {E.PHASE_ENV: "1"}
        with self.assertRaises(E.ProtectedPhaseRefused):
            E.run_protected_conformance(spec, LAKE, LAKE, E.ConsumerResultAdapter(), environ=env)
        with self.assertRaises(E.ProtectedPhaseRefused):
            E.run_protected_conformance(spec, LAKE, LAKE, E.ConsumerResultAdapter(),
                                        expected_sha256="0" * 64, environ=env)

    def test_protected_phase_passes_gate_then_stops_at_unregistered_reference(self):
        spec = E.load_spec()
        env = {E.PHASE_ENV: "1"}
        with self.assertRaises(E.ProtectedReferenceUnavailable):
            E.run_protected_conformance(spec, LAKE, LAKE, E.ConsumerResultAdapter(),
                                        expected_sha256=spec["spec_sha256"], environ=env)

    def test_unimplemented_adapter_reports_not_implemented_not_pass(self):
        if not LAKE_PRESENT:
            self.skipTest("lake not present")
        spec = E.load_spec()
        result = E.run_observation_domain(spec, LAKE, E.ConsumerResultAdapter())
        self.assertEqual(result["binding"]["status"], "NOT_IMPLEMENTED")
        for key, rows in result["cases"].items():
            for row in rows:
                self.assertNotEqual(row["status"], "PASS", (key, row))
            clock = [r for r in rows if r["quantity"] == "CLOCK_IDENT_A"][0]
            self.assertEqual(clock["status"], "NOT_IMPLEMENTED")


class CaptureAllowlistTests(unittest.TestCase):
    RAW = json.dumps({
        "capture_error_bound_s": 2e-6, "contract_id": "BSMB-FOUR-EDGE-CAPTURE-1.0",
        "mechanism": "SIMULATED_EXTERNAL_HARDWARE_CAPTURE", "capture_accuracy_status": "ASSUMED",
        "fit_edge_indices": [0, 3], "held_out_edge_indices": [1, 2],
        "reference_clock_id": "external-pulse-clock", "reference_edge_times_s": [0.0, 1.0, 2.0, 3.0],
        "recording_hashes": {"force": "x"}, "source_manifest_sha256": "y",
        "devices": {"force": {"clock_id": "force", "edge_native_times_s": [0.1, 1.1, 2.1, 3.1]},
                    "lpt": {"clock_id": "lpt", "edge_native_times_s": [0.2, 1.2, 2.2, 3.2],
                            "reference_edge_times_s": [9.0]}}}).encode("utf-8")

    @staticmethod
    def _keys(obj, out):
        if isinstance(obj, dict):
            for k, v in obj.items():
                out.add(k)
                CaptureAllowlistTests._keys(v, out)
        elif isinstance(obj, list):
            for v in obj:
                CaptureAllowlistTests._keys(v, out)
        return out

    def test_loader_never_returns_reference_keys(self):
        view = E.extract_capture_device_view(self.RAW)
        keys = self._keys(view, set())
        self.assertFalse([k for k in keys if k.startswith("reference")], keys)
        self.assertEqual(view["devices"]["force"]["edge_native_times_s"], [0.1, 1.1, 2.1, 3.1])
        self.assertEqual(view["fit_edge_indices"], [0, 3])
        self.assertEqual(set(view["devices"]["lpt"]), {"edge_native_times_s"})

    @unittest.skipUnless(LAKE_PRESENT, "lake not present")
    def test_lake_capture_view_exposes_only_allowlisted_keys(self):
        spec = E.load_spec()
        case = next(c for c in spec["cases"] if c["case_key"] == "guide_827b4359")
        view = E.load_capture_device_view(LAKE, case["capture_evidence"])
        self.assertEqual(set(view), set(E.CAPTURE_TOP_KEYS) | {"devices"})
        self.assertEqual(set(view["devices"]), {"force", "lpt"})


class ConsumerBindingAndProjectionTests(unittest.TestCase):
    PACKAGES = [f"p{i}" for i in range(8)]

    def _records(self, rev="abc123", build="b1"):
        return [dict(package_id=p, consumer_revision=rev, native_build=build, attempt_id=f"a{p}")
                for p in self.PACKAGES]

    def test_single_head_is_accepted(self):
        result = E.check_single_head(self._records(), self.PACKAGES)
        self.assertEqual(result["status"], "SINGLE_INTEGRATED_HEAD")

    def test_mixed_revision_is_refused(self):
        records = self._records()
        records[3]["consumer_revision"] = "old999"
        with self.assertRaises(E.ConsumerRevisionMixed):
            E.check_single_head(records, self.PACKAGES)

    def test_incomplete_or_duplicate_attempts_are_refused(self):
        with self.assertRaises(E.ConsumerRevisionMixed):
            E.check_single_head(self._records()[:7], self.PACKAGES)
        records = self._records() + [self._records()[0]]
        with self.assertRaises(E.ConsumerRevisionMixed):
            E.check_single_head(records, self.PACKAGES)

    def test_projection_refusal_rule(self):
        self.assertEqual(E.classify_projection(E.REFUSAL_SLACK, 2272), "CORRECT_REFUSAL")
        self.assertEqual(E.classify_projection(E.REFUSAL_SLACK, 0), "FAIL")
        self.assertEqual(E.classify_projection("LPT_CABLE_GEOMETRY_UNSUPPORTED", 0), "FAIL")
        self.assertEqual(E.classify_projection("LPT_CABLE_GEOMETRY_UNSUPPORTED", 5), "CORRECT_REFUSAL")
        self.assertEqual(E.classify_projection("SOME_OTHER_CODE", 5), "FAIL")


class RelativeMapTests(unittest.TestCase):
    CLOCK_LPT = {"offset_s": -0.0137, "drift_ppm": -60.0}
    CLOCK_FORCE = {"offset_s": 0.0021, "drift_ppm": 35.0}

    def _exact_truth_map(self):
        from fractions import Fraction
        y0 = R.true_relative_map(0, self.CLOCK_LPT, self.CLOCK_FORCE)
        beta = R.device_rate(35.0) / R.device_rate(-60.0)
        return y0, beta

    def test_parse_rational_is_exact(self):
        from fractions import Fraction
        self.assertEqual(R.parse_rational("-3/7"), Fraction(-3, 7))
        with self.assertRaises(ValueError):
            R.parse_rational("1.5")
        with self.assertRaises(ValueError):
            R.parse_rational("1/0")

    def test_exact_true_map_passes_with_zero_error(self):
        from fractions import Fraction
        alpha, beta = self._exact_truth_map()
        lpt_window = [0.0, 0.5, 1.0, 1.5]
        result = R.relative_map_check(alpha, beta, Fraction(1, 10 ** 9), lpt_window,
                                      self.CLOCK_LPT, self.CLOCK_FORCE)
        self.assertTrue(result["pass"])
        self.assertEqual(result["max_error_s"], 0)
        self.assertEqual(result["physical_time_claim"], "INFORMATIONAL_NOT_CLAIMED")

    def test_offset_beyond_b_total_fails_and_locates_max_error(self):
        from fractions import Fraction
        alpha, beta = self._exact_truth_map()
        lpt_window = [0.0, 0.5, 1.0, 1.5]
        result = R.relative_map_check(alpha + Fraction(1, 1000), beta, Fraction(1, 10 ** 4), lpt_window,
                                      self.CLOCK_LPT, self.CLOCK_FORCE)
        self.assertFalse(result["pass"])
        self.assertLess(result["margin_s"], 0)
        self.assertIn(result["max_error_location_lpt_native_s"], [F(v) for v in lpt_window])

    def test_b_total_at_error_is_binary_pass(self):
        from fractions import Fraction
        alpha, beta = self._exact_truth_map()
        shifted = alpha + Fraction(1, 1000)
        err = R.relative_map_check(shifted, beta, Fraction(1), [0.0, 1.0], self.CLOCK_LPT, self.CLOCK_FORCE)["max_error_s"]
        self.assertTrue(R.relative_map_check(shifted, beta, err, [0.0, 1.0], self.CLOCK_LPT, self.CLOCK_FORCE)["pass"])
        self.assertFalse(R.relative_map_check(shifted, beta, err - Fraction(1, 10 ** 30), [0.0, 1.0],
                                              self.CLOCK_LPT, self.CLOCK_FORCE)["pass"])


class ClockReceiptComparisonTests(unittest.TestCase):
    def setUp(self):
        self.x = [0.0, 1.9, 4.2, 6.0]
        self.y = [0.00021 + 1.00003 * x + d for x, d in zip(self.x, [1e-6, -1e-6, 5e-7, -5e-7])]
        self.view = {"contract_id": E.CAPTURE_CONTRACT, "mechanism": E.CAPTURE_MECHANISM,
                     "fit_edge_indices": [0, 3], "held_out_edge_indices": [1, 2],
                     "capture_error_bound_s": 2e-6,
                     "devices": {"lpt": {"edge_native_times_s": self.x},
                                 "force": {"edge_native_times_s": self.y}}}
        ident = R.affine_identification(self.x, self.y, 2e-6)
        self.ident = ident

    def _receipt(self, **over):
        from fractions import Fraction
        # The consumer emits each vertex as (beta, alpha) (bounded_affine_clock.py: `for beta, alpha in polygon`).
        vertices = [[f"{b.numerator}/{b.denominator}", f"{a.numerator}/{a.denominator}"]
                    for a, b in self.ident["vertices"]]
        betas = [b for _, b in self.ident["vertices"]]
        lo, hi = min(betas), max(betas)
        receipt = {"status": "ADMITTED", "polygon_vertices": vertices,
                   "beta_interval": [f"{lo.numerator}/{lo.denominator}", f"{hi.numerator}/{hi.denominator}"],
                   "B_total_s": float(max(R.clock_envelope(self.ident, F(x)) for x in (0.0, 6.0))) + 1e-12}
        receipt.update(over)
        return receipt

    def _adapter(self, receipt):
        class Fixed(E.ConsumerResultAdapter):
            def clock_identification(self, case_key):
                return receipt
        return Fixed()

    def test_exact_receipt_passes(self):
        row = E._compare_clock("k", self._adapter(self._receipt()), self.view, expect_no_map=False)
        self.assertEqual(row["status"], "PASS", row)
        self.assertTrue(row["polygon_exact"] and row["beta_interval_exact"])

    def test_one_vertex_off_by_one_ulp_of_rational_fails(self):
        receipt = self._receipt()
        num, den = receipt["polygon_vertices"][0][0].split("/")
        receipt["polygon_vertices"][0][0] = f"{int(num) + 1}/{den}"
        row = E._compare_clock("k", self._adapter(receipt), self.view, expect_no_map=False)
        self.assertEqual(row["status"], "FAIL")
        self.assertFalse(row["polygon_exact"])

    def test_b_total_too_small_fails(self):
        row = E._compare_clock("k", self._adapter(self._receipt(B_total_s=0.0)), self.view, expect_no_map=False)
        self.assertEqual(row["status"], "FAIL")
        self.assertFalse(row["envelope_ok"])


class LakeBackedTests(unittest.TestCase):
    @unittest.skipUnless(LAKE_PRESENT, "lake not present")
    def test_regenerated_spec_matches_committed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-I", str(SPEC_DIR / "make_spec.py"), "--out-dir", tmp],
                           check=True, capture_output=True)
            self.assertEqual((Path(tmp) / "spec-v1.json").read_bytes(), (SPEC_DIR / "spec-v1.json").read_bytes())

    @unittest.skipUnless(LAKE_PRESENT, "lake not present")
    def test_force_identity_pass_and_fail_on_spatial_hold(self):
        spec = E.load_spec()
        case = next(c for c in spec["cases"] if c["case_key"] == "spatial_ea5349b7")
        source = E.load_source_csv(LAKE, case["source_streams"]["force"])

        class Exact(E.ConsumerResultAdapter):
            def force_samples(self, case_key):
                return {"force_left_N": list(source["force_left_N"]), "force_right_N": list(source["force_right_N"])}

        class Perturbed(Exact):
            def force_samples(self, case_key):
                values = super().force_samples(case_key)
                values["force_left_N"][10] += 0.152587890625
                return values

        self.assertEqual(E._compare_force_samples("spatial_ea5349b7", Exact(), source)["status"], "PASS")
        self.assertEqual(E._compare_force_samples("spatial_ea5349b7", Perturbed(), source)["status"], "FAIL")

    @unittest.skipUnless(LAKE_PRESENT, "lake not present")
    def test_source_digest_tamper_is_detected(self):
        spec = E.load_spec()
        entry = dict(next(c for c in spec["cases"] if c["case_key"] == "spatial_ea5349b7")["source_streams"]["force"])
        entry["sha256"] = "0" * 64
        with self.assertRaises(E.SpecIntegrityError):
            E.load_source_bytes(LAKE, entry)


if __name__ == "__main__":
    unittest.main()
