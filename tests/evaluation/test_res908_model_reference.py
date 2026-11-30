"""MODEL_REFERENCE_NOISELESS_V1 tests: the noiseless model is checked against the producer's own acquire_force on
synthetic latent loads. The producer's acquire_force adds noise and ADC; with noise 0 the only difference left is
the ADC rounding (half a step), which the test enforces. No protected data is read."""

import json
import random
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from biosyngen.i1.instruments import DeviceClock  # noqa: E402
from biosyngen.spatial.force_acquisition import ADC_STEP_N, acquire_force  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import model_reference as MR  # noqa: E402
from evaluation.res908 import truth_normalizer as TN  # noqa: E402


def _synthetic(n=400, seed=5):
    rng = random.Random(seed)
    edges = [0.001 * k for k in range(n + 1)]
    loads = [[rng.uniform(0, 600), rng.uniform(0, 400)] for _ in range(n)]
    return edges, loads


class ProducerEquivalence(unittest.TestCase):
    def test_model_matches_producer_acquisition_exactly_after_adc(self):
        """With noise 0, the producer ADC of the noiseless model equals acquire_force output bit for bit."""
        from biosyngen.spatial.force_acquisition import ADC_POSITIVE_LIMIT_N, ADC_RANGE_N
        edges, loads = _synthetic()
        samples, truth = acquire_force(edges, loads, DeviceClock(.001, .0021, 35.0), seed=11, noise_sd_n=0.0)
        self.assertEqual(len(truth), len(samples))
        model = MR.noiseless_force_model(edges, loads, list(truth))

        def adc(value):  # the producer's rounding, force_acquisition.py:81-82
            return round(max(-ADC_RANGE_N, min(ADC_POSITIVE_LIMIT_N, value)) / ADC_STEP_N) * ADC_STEP_N

        for k, s in enumerate(samples):
            self.assertEqual(adc(model["left"][k]), s.fz_left_n, k)
            self.assertEqual(adc(model["right"][k]), s.fz_right_n, k)

    def test_constant_load_settles_to_the_load(self):
        edges = [0.001 * k for k in range(801)]
        loads = [[250.0, 150.0]] * 800
        instants = [0.5 + 0.001 * k for k in range(100)]
        model = MR.noiseless_force_model(edges, loads, instants)
        self.assertAlmostEqual(model["left"][-1], 250.0, places=6)
        self.assertAlmostEqual(model["right"][-1], 150.0, places=6)

    def test_informational_report_is_never_a_verdict(self):
        edges, loads = _synthetic(n=100)
        instants = [0.001 * k + 0.0005 for k in range(100)]
        model = MR.noiseless_force_model(edges, loads, instants)
        latent = MR.latent_piecewise(edges, loads, instants)
        info = MR.informational_discrepancy(model, latent, instants)
        self.assertEqual(info["verdict"], "NONE_NOT_A_CHECK")
        self.assertIn("total", info)


class FORCEComparison(unittest.TestCase):
    def _model(self):
        edges, loads = _synthetic(n=300, seed=9)
        instants = [0.001 * k + 0.0003 for k in range(299)]
        model = MR.noiseless_force_model(edges, loads, instants)
        return model, instants

    def _exact_stats(self, model, times):
        out = {}
        for name, vals in (("left", model["left"]), ("right", model["right"]),
                           ("total", [a + b for a, b in zip(model["left"], model["right"])])):
            integral = sum((times[k + 1] - times[k]) * (vals[k] + vals[k + 1]) / 2 for k in range(len(vals) - 1))
            out[name] = {"mean": sum(vals) / len(vals), "peak": max(abs(v) for v in vals), "integral": integral}
        return out

    def test_exact_consumer_passes_and_biased_consumer_fails(self):
        model, instants = self._model()
        step = ADC_STEP_N
        stats = self._exact_stats(model, instants)
        good = E2.force_stats_b(stats, model, instants, {"left": 0.15, "right": 0.15}, step)
        self.assertEqual(good["left"]["mean"]["status"], "PASS")
        self.assertEqual(good["total"]["integral"]["status"], "PASS")
        biased = {k: dict(v) for k, v in stats.items()}
        biased["left"]["mean"] += 10.0
        bad = E2.force_stats_b(biased, model, instants, {"left": 0.15, "right": 0.15}, step)
        self.assertEqual(bad["left"]["mean"]["status"], "FAIL")
        self.assertEqual(bad["right"]["mean"]["status"], "PASS")

    def test_model_discrepancy_allowance_is_zero(self):
        from evaluation.res908 import references_v2 as V
        self.assertEqual(V.FORCE_MODEL_DISCREPANCY_ALLOWANCE_N, 0)


class ProtocolEvidence(unittest.TestCase):
    def test_taut_package_is_the_pilot_deadlift_case(self):
        """trial-00000524-0001 is index 1 of the public RES524 pilot config (seed 524): protocol deadlift."""
        cfg = json.loads((REPO / "docs/i3/RES524_PILOT_CONFIG.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["cases"][1]["protocol"], "deadlift")
        self.assertEqual(cfg["cases"][0]["protocol"], "guided_vertical")
        self.assertEqual(TN.COMPARABILITY["PLANAR_CABLE_TAUT"]["FORCE_STATS_B_MODEL"], TN.MODEL_MISMATCH)


if __name__ == "__main__":
    unittest.main()
