"""RES-908 amendment 3 synthetic tests. Pure in-memory fixtures and the repo-local spec file only; no protected
data is read and run_amendment_v3.run is never called."""

import json
import math
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from statistics import NormalDist

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import evaluate_v3 as E3  # noqa: E402
from evaluation.res908 import make_spec_v3 as MS3  # noqa: E402
from evaluation.res908 import references_v2 as V  # noqa: E402
from evaluation.res908 import run_phase_b_v2 as PB  # noqa: E402

ALPHA = 1e-3
STEP = 5000 / 32768


# ------------------------------------------------------------------ 1. spec build and integrity

class SpecIntegrity(unittest.TestCase):
    def test_build_writes_spec_and_digest_that_load(self):
        rules_sha, file_sha = MS3.build()
        self.assertTrue(MS3.OUT.exists() and MS3.SHA.exists())
        spec, loaded_file_sha = E3.load_spec_v3()
        self.assertEqual(spec["spec_rules_sha256"], rules_sha)
        self.assertEqual(loaded_file_sha, file_sha)
        self.assertEqual(spec["schema"], E3.SCHEMA_V3)
        self.assertEqual(MS3.SHA.read_text(encoding="ascii").split()[0], rules_sha)

    def test_one_byte_change_in_a_copy_is_refused(self):
        MS3.build()
        tmp = Path(tempfile.mkdtemp(prefix="res908v3-spec-"))
        try:
            copy, copy_sha = tmp / "spec-v3-amendment.json", tmp / "spec-v3-amendment.sha256"
            shutil.copyfile(MS3.OUT, copy)
            shutil.copyfile(MS3.SHA, copy_sha)
            data = copy.read_bytes()
            needle = b'"claim_ceiling":"C0_C1'
            self.assertEqual(data.count(needle), 1)
            copy.write_bytes(data.replace(needle, b'"claim_ceiling":"C0_C2'))
            with self.assertRaises(E.SpecIntegrityError):
                E3.load_spec_v3(path=copy, hash_path=copy_sha)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ 2. thresholds with M = 45

class ForceThresholds(unittest.TestCase):
    def test_mean_threshold_uses_family_45(self):
        n, sigma = 4401, 1.5
        got = E3.force_thresholds_v3(sigma, n, STEP, [1.0] * n)["mean"]
        expected = NormalDist().inv_cdf(1 - ALPHA / 90) * sigma / math.sqrt(n) + STEP / 2
        self.assertAlmostEqual(got, expected, delta=1e-12)
        self.assertEqual(E3.M_FORCE, 45)


# ------------------------------------------------------------------ 3. force_stats_v3

def _times(n):
    return [0.001 * k for k in range(n)]


def _exact(values, times):
    integral = sum((times[k + 1] - times[k]) * (values[k] + values[k + 1]) / 2 for k in range(len(values) - 1))
    return {"mean": sum(values) / len(values), "peak": max(abs(v) for v in values), "integral": integral}


class ForceStatsV3(unittest.TestCase):
    def setUp(self):
        self.n = 400
        self.times = _times(self.n)
        self.left = [300 + 120 * math.sin(0.05 * k) for k in range(self.n)]
        self.right = [200 + 90 * math.cos(0.03 * k) for k in range(self.n)]
        self.model = {"left": self.left, "right": self.right}
        self.sigma = {"left": 1.5, "right": 1.5}
        total = [a + b for a, b in zip(self.left, self.right)]
        self.exact = {"left": _exact(self.left, self.times), "right": _exact(self.right, self.times),
                      "total": _exact(total, self.times)}

    def _stats(self, stats):
        return E3.force_stats_v3(stats, self.model, self.times, self.sigma, STEP)

    def test_exact_model_statistics_pass(self):
        out = self._stats(self.exact)
        for ch in ("left", "right", "total"):
            for m in ("mean", "peak", "integral"):
                self.assertEqual(out[ch][m]["status"], "PASS", (ch, m))

    def test_mean_shifted_by_ten_thresholds_fails_only_that_metric(self):
        th = E3.force_thresholds_v3(1.5, self.n, STEP, V.trapezoid_weights(self.times))["mean"]
        biased = {k: dict(v) for k, v in self.exact.items()}
        biased["left"]["mean"] += 10 * th
        out = self._stats(biased)
        self.assertEqual(out["left"]["mean"]["status"], "FAIL")
        self.assertEqual(out["left"]["peak"]["status"], "PASS")
        self.assertEqual(out["left"]["integral"]["status"], "PASS")
        self.assertEqual(out["right"]["mean"]["status"], "PASS")
        self.assertEqual(out["total"]["mean"]["status"], "PASS")

    def test_missing_value_is_not_emitted(self):
        partial = {k: dict(v) for k, v in self.exact.items()}
        del partial["right"]["peak"]
        out = self._stats(partial)
        self.assertEqual(out["right"]["peak"]["status"], "NOT_EMITTED")
        self.assertEqual(out["right"]["mean"]["status"], "PASS")


# ------------------------------------------------------------------ 4. residual_rows

class ResidualRows(unittest.TestCase):
    def setUp(self):
        self.n = 4000
        rng = random.Random(20261130)
        self.model = [250 + 180 * math.sin(0.01 * k) + 40 * math.cos(0.003 * k) for k in range(self.n)]
        self.rng = rng

    def _observed(self, sd):
        noisy = [m + self.rng.gauss(0.0, sd) for m in self.model]
        return [round(x / STEP) * STEP for x in noisy]  # round-to-step quantization

    def test_quantized_noise_at_declared_sd_passes(self):
        rows = E3.residual_rows(self._observed(1.5), self.model, 1.5, STEP)
        self.assertEqual(rows["mean"]["status"], "PASS")
        self.assertEqual(rows["sd"]["status"], "PASS")
        self.assertEqual(rows["max"]["status"], "PASS")
        self.assertEqual(rows["n"], self.n)

    def test_noise_at_double_sd_fails_sd(self):
        rows = E3.residual_rows(self._observed(3.0), self.model, 1.5, STEP)
        self.assertEqual(rows["sd"]["status"], "FAIL")
        self.assertGreater(rows["sd"]["value"], rows["sd"]["interval"][1])


# ------------------------------------------------------------------ 5. event_bracket_b with a fake adapter

class _Bundle:
    def __init__(self, docs):
        self._docs = docs

    def has(self, name):
        return name in self._docs

    def read(self, name):
        return self._docs[name]


class _Adapter:
    def __init__(self, bundle):
        self._bundle = bundle

    def bundle(self, case_key):
        return self._bundle


def _event(name, lo, hi, decl, at):
    return {"event_definition_id": name,
            "mathematical_event_bracket": {"lower": {"sample_index": lo}, "upper": {"sample_index": hi}},
            "declaration": {"sample_index": decl},
            "observable_crossing": {"at": {"sample_index": at}}}


ONSET = "GUIDED_VERTICAL_MOVEMENT_ONSET_V1"
REVERSAL = "GUIDED_VERTICAL_COORDINATE_REVERSAL_V1"
TERMINATION = "GUIDED_VERTICAL_MOVEMENT_TERMINATION_V1"


def _payload(events=None):
    if events is None:
        events = [_event(ONSET, 499, 1200, 1305, 1200),
                  _event(REVERSAL, 2192, 2207, 2222, 2207),
                  _event(TERMINATION, 3199, 3900, 3105, 3199)]
    return {"state": "COMPUTED", "events": events, "rejected_candidates": []}


REF_DOC = {"lpt_true_sample_times_s": [i / 1000 for i in range(4401)],
           "events": {"mathematical_motion_start_s": 1.2, "bottom_s": 2.2, "motion_end_s": 3.2}}
CASE = {"case_key": "guide_827b4359"}


def _run_event(payload=None, events=None, ref_doc=REF_DOC):
    docs = {"guided_vertical_events.json": {"payload": payload if payload is not None else _payload(events)}}
    return E3.event_bracket_b(CASE, _Adapter(_Bundle(docs)), ref_doc)


class EventBracketB(unittest.TestCase):
    def test_contained_causal_events_pass(self):
        out = _run_event()
        self.assertEqual(out["status"], "PASS", out)
        self.assertTrue(all(out["checks"].values()))

    def test_onset_bracket_upper_too_early_fails(self):
        events = _payload()["events"]
        events[0] = _event(ONSET, 499, 1150, 1305, 1200)
        out = _run_event(events=events)
        self.assertEqual(out["status"], "FAIL")
        self.assertFalse(out["checks"]["EVENT_CONTAINMENT." + ONSET])

    def test_event_order_differs_fails(self):
        events = _payload()["events"]
        out = _run_event(events=[events[1], events[0], events[2]])
        self.assertEqual(out["status"], "FAIL")
        self.assertFalse(out["checks"]["EVENT_UNIQUE"])

    def test_onset_declared_before_reference_fails(self):
        events = _payload()["events"]
        events[0] = _event(ONSET, 499, 1200, 1150, 1200)
        out = _run_event(events=events)
        self.assertEqual(out["status"], "FAIL")
        self.assertFalse(out["checks"]["EVENT_CAUSAL_DECLARATION." + ONSET])

    def test_missing_artifact_is_not_emitted(self):
        adapter = _Adapter(_Bundle({}))
        out = E3.event_bracket_b(CASE, adapter, REF_DOC)
        self.assertEqual(out["status"], "NOT_EMITTED")


# ------------------------------------------------------------------ 6. window_statistics mapping

class WindowStatistics(unittest.TestCase):
    def test_hooks_map_to_channels(self):
        def hook(plate, op, value):
            return {"payload": {"plate": plate, "operation": op, "value": value}}

        results = [hook("LEFT", "SAMPLE_MEAN", 1.0), hook("RIGHT", "SAMPLE_MEAN", 2.0),
                   hook("BOTH", "SAMPLE_MEAN", 99.0),  # not a total mean: must be ignored
                   hook("BOTH", "BILATERAL_OBSERVED_SUM", 3.0),
                   hook("LEFT", "OBSERVED_PEAK", 4.0), hook("TOTAL", "OBSERVED_PEAK", 5.0),
                   hook("RIGHT", "OBSERVATION_DOMAIN_INTEGRAL", 6.0),
                   hook("TOTAL", "OBSERVATION_DOMAIN_INTEGRAL", 7.0),
                   hook("UNKNOWN", "SAMPLE_MEAN", 8.0)]
        out = E3.window_statistics(results)
        self.assertEqual(out["left"], {"mean": 1.0, "peak": 4.0, "integral": None})
        self.assertEqual(out["right"], {"mean": 2.0, "peak": None, "integral": 6.0})
        self.assertEqual(out["total"], {"mean": 3.0, "peak": 5.0, "integral": 7.0})


# ------------------------------------------------------------------ 7. admit_case_v3

PROJECTION_POLICY = {"kind": "consumer-projection", "rate_hz": 1000}


class AdmitCaseV3(unittest.TestCase):
    def setUp(self):
        self.case = {"case_key": "guide_827b4359", "package_id": "pkg-guide",
                     "source_manifest": {"sha256": "ab" * 32}}
        self.pin = {"consumer_attempt_id": "att-1", "consumer_revision": "rev-7", "native_build": "nb" * 32,
                    "image_id": "sha256:img1", "projection_id": "proj-1", "projection_policy": PROJECTION_POLICY}

    def _record(self, **iso_overrides):
        iso = {k: f"value-{k}" for k in E2.ISOLATION_KEYS}
        iso.update(probe_passed=True, native_extension_sha256=self.pin["native_build"],
                   image_id=self.pin["image_id"], projection_id=self.pin["projection_id"],
                   projection_policy=PROJECTION_POLICY)
        iso.update(iso_overrides)
        return {"attempt_id": "att-1", "package_id": "pkg-guide", "source_manifest_sha256": "ab" * 32,
                "consumer_revision": "rev-7", "native_build": self.pin["native_build"], "isolation": iso}

    def test_consistent_record_has_no_reasons(self):
        self.assertEqual(E3.admit_case_v3(self.case, self.pin, self._record(), {}), [])

    def test_superseded_attempt_is_refused(self):
        reasons = E3.admit_case_v3(self.case, self.pin, self._record(), {"att-1": {"reason_code": "R9"}})
        self.assertTrue(any("superseded" in r for r in reasons), reasons)

    def test_image_mismatch_is_refused(self):
        reasons = E3.admit_case_v3(self.case, self.pin, self._record(image_id="sha256:other"), {})
        self.assertTrue(any("image" in r for r in reasons), reasons)


# ------------------------------------------------------------------ 8. named_statuses and case_verdict

class NamedStatusesAndVerdict(unittest.TestCase):
    def test_new_rows_flatten_to_dotted_names(self):
        b_rows = {
            "FORCE_STATS_B_MODEL_PLANAR": {"reference": {"model": "x"}, "result": {
                ch: {m: {"status": "PASS"} for m in ("mean", "peak", "integral")} for ch in ("left", "right", "total")}},
            "PLANAR_REFERENCE_RESIDUAL_B": {"result": {
                ch: {m: {"status": "PASS"} for m in ("mean", "sd", "max")} for ch in ("left", "right")}},
            "EVENT_BRACKET_B": {"status": "PASS", "checks": {}},
        }
        named = dict(PB.named_statuses([], b_rows))
        self.assertEqual(named["FORCE_STATS_B_MODEL_PLANAR.left.mean"], "PASS")
        self.assertEqual(named["FORCE_STATS_B_MODEL_PLANAR.total.integral"], "PASS")
        self.assertEqual(named["PLANAR_REFERENCE_RESIDUAL_B.right.sd"], "PASS")
        self.assertEqual(named["EVENT_BRACKET_B"], "PASS")
        self.assertEqual(len(named), 3 * 3 + 2 * 3 + 1)

    def test_all_pass_gives_pass_and_one_fail_gives_fail(self):
        named = [("A.left.mean", "PASS"), ("B.sd", "PASS"), ("C", "PASS")]
        self.assertEqual(E2.case_verdict(named)["verdict"], "PASS")
        self.assertEqual(E2.case_verdict(named + [("D", "FAIL")])["verdict"], "FAIL")

    def test_named_flatten_feeds_verdict(self):
        b_rows = {"PLANAR_REFERENCE_RESIDUAL_B": {"result": {"left": {"mean": {"status": "PASS"}}}}}
        self.assertEqual(E2.case_verdict(PB.named_statuses([], b_rows))["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
