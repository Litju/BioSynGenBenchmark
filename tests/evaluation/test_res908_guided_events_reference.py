"""Unit tests for the RES-908 amendment-v3 guided-events reference (unittest, manufactured data)."""

import copy
import math
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from evaluation.res908 import references_v3 as V3  # noqa: E402

Q = 1e-4
RATE = 1000.0
N = 4401


def _manufactured(base=1.2, tempo=1.0):
    """Analytic sin^4 guide family, sampled at 1 kHz, quantised to the encoder grid."""
    idx = list(range(N))
    t = [i / 1000 for i in idx]
    z = []
    for ti in t:
        if base < ti < base + 2 * tempo:
            u = (ti - base) / (2 * tempo)
            z.append(1.5 - 0.4 * math.sin(math.pi * u) ** 4)
        else:
            z.append(1.5)
    enc = [math.floor(zi / Q) * Q for zi in z]
    d = [e - enc[0] for e in enc]
    return idx, t, d


def _payload_from(ref):
    """Build a consumer-shaped payload from a COMPUTED reference result."""
    def obs(prev_key, at_key, block):
        return {"previous": {"sample_index": block[prev_key]},
                "at": {"sample_index": block[at_key]}}

    def event(defn, block, observable, direction=None):
        ev = {
            "event_definition_id": defn,
            "mathematical_event_bracket": {"lower": {"sample_index": block["bracket_lower"]},
                                           "upper": {"sample_index": block["bracket_upper"]}},
            "declaration": {"sample_index": block["declaration"]},
            "confirmation": {"first": {"sample_index": block["confirmation_first"]},
                             "last": {"sample_index": block["confirmation_last"]}},
            "observable_crossing": observable,
        }
        if direction is not None:
            ev["direction"] = direction
        return ev

    rev = ref["reversal"]
    onset = ref["onset"]
    term = ref["termination"]
    return {
        "parameters": {
            "rest_window_samples": ref["rest_window_samples"],
            "confirmation_samples": ref["confirmation_samples"],
            "onset_threshold_m": ref["thresholds"]["onset"],
            "termination_threshold_m": ref["thresholds"]["termination"],
            "reversal_threshold_m": ref["thresholds"]["reversal"],
        },
        "events": [
            event("GUIDED_VERTICAL_MOVEMENT_ONSET_V1", onset,
                  obs("crossing_previous", "crossing_at", onset), ref["direction"]),
            event("GUIDED_VERTICAL_COORDINATE_REVERSAL_V1", rev,
                  {"plateau_first": {"sample_index": rev["plateau_first"]},
                   "plateau_last": {"sample_index": rev["plateau_last"]}}),
            event("GUIDED_VERTICAL_MOVEMENT_TERMINATION_V1", term,
                  obs("crossing_previous", "crossing_at", term)),
        ],
    }


class GuidedEventsReferenceTest(unittest.TestCase):

    def test_brackets_contain_expected_event_times(self):
        idx, t, d = _manufactured(base=1.2, tempo=1.0)
        ref = V3.guided_events_reference(idx, t, d, Q, RATE)
        self.assertEqual(ref["state"], "COMPUTED")
        self.assertEqual(ref["direction"], "DOWN")
        self.assertEqual(ref["rest_window_samples"], 500)
        self.assertEqual(ref["confirmation_samples"], 10)
        for block, expected in (("onset", 1.2), ("reversal", 2.2), ("termination", 3.2)):
            lo = ref[block]["bracket_lower"] / 1000
            hi = ref[block]["bracket_upper"] / 1000
            self.assertLessEqual(lo, expected, block)
            self.assertLessEqual(expected, hi, block)

    def test_refuses_on_sample_index_gap(self):
        idx, t, d = _manufactured()
        idx = idx[:2000] + [i + 1 for i in idx[2000:]]
        res = V3.guided_events_reference(idx, t, d, Q, RATE)
        self.assertEqual(res, {"state": "REFUSED", "code": "EVENT_GAP_IN_RECORD"})

    def test_refuses_on_noisy_rest_window(self):
        idx, t, d = _manufactured()
        d = list(d)
        d[100] += 0.01  # peak-to-peak 0.01 m >> 2q in the start rest window
        res = V3.guided_events_reference(idx, t, d, Q, RATE)
        self.assertEqual(res, {"state": "REFUSED", "code": "EVENT_REST_WINDOW_NOT_QUIESCENT"})

    def test_mirrored_upward_movement_is_direction_up_with_same_brackets(self):
        idx, t, d = _manufactured(base=1.2, tempo=1.0)
        d_up = [-x for x in d]
        ref = V3.guided_events_reference(idx, t, d_up, Q, RATE)
        self.assertEqual(ref["state"], "COMPUTED")
        self.assertEqual(ref["direction"], "UP")
        for block, expected in (("onset", 1.2), ("reversal", 2.2), ("termination", 3.2)):
            self.assertLessEqual(ref[block]["bracket_lower"] / 1000, expected, block)
            self.assertLessEqual(expected, ref[block]["bracket_upper"] / 1000, block)

    def test_isolated_spike_only_adds_rejected_candidate(self):
        idx, t, d = _manufactured(base=1.2, tempo=1.0)
        base = V3.guided_events_reference(idx, t, d, Q, RATE)
        spiked = list(d)
        spiked[700] += 3e-4  # isolated spike at t = 0.7 s, back to rest at sample 701
        res = V3.guided_events_reference(idx, t, spiked, Q, RATE)
        self.assertEqual(res["state"], "COMPUTED")
        self.assertEqual(res["rejected_crossings"], [700])
        self.assertEqual(base["rejected_crossings"], [])
        for key in ("crossing_previous", "crossing_at", "declaration",
                    "confirmation_first", "confirmation_last", "bracket_lower", "bracket_upper"):
            self.assertEqual(res["onset"][key], base["onset"][key], key)
        self.assertEqual(res["direction"], base["direction"])
        self.assertLessEqual(res["onset"]["bracket_lower"] / 1000, 1.2)
        self.assertLessEqual(1.2, res["onset"]["bracket_upper"] / 1000)

    def test_compare_passes_on_own_reference_payload(self):
        idx, t, d = _manufactured()
        ref = V3.guided_events_reference(idx, t, d, Q, RATE)
        payload = _payload_from(ref)
        result = V3.compare_guided_events(payload, ref)
        self.assertEqual(result["status"], "PASS", result["mismatches"])
        self.assertEqual(result["mismatches"], [])

    def test_compare_fails_when_one_bracket_id_is_altered(self):
        idx, t, d = _manufactured()
        ref = V3.guided_events_reference(idx, t, d, Q, RATE)
        payload = copy.deepcopy(_payload_from(ref))
        payload["events"][0]["mathematical_event_bracket"]["lower"]["sample_index"] += 1
        result = V3.compare_guided_events(payload, ref)
        self.assertEqual(result["status"], "FAIL")
        fields = [m["field"] for m in result["mismatches"]]
        self.assertIn("onset.bracket_lower", fields)


if __name__ == "__main__":
    unittest.main()
