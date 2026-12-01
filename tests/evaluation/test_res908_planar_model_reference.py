"""RES-908 amendment v3: the evaluator planar noiseless FORCE reference against the pinned producer chain.

Software verification only (C0). The producer's own observe_dual_plates is run with noise removed and an ADC so
fine that quantization is negligible; the evaluator reference, which never imports the producer, is fed the same
retained representation the protected catalog holds (support_intervals rows, impulses, contact routing, true
force instants) and must reproduce the producer's noiseless filtered vertical channels. No protected data is read.
"""

import csv
from dataclasses import asdict, replace
import io
import json
from pathlib import Path
import random
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from biosyngen.i2.acquisition import DUAL_1KHZ_V1  # noqa: E402
from biosyngen.i2.instruments import observe_dual_plates  # noqa: E402
from biosyngen.i2.paired_export import build_case  # noqa: E402
from evaluation.res908 import model_reference_planar as P  # noqa: E402


def _support_bytes(world):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(("start_s", "end_s", "contact_id", "fx_N", "fz_N"))
    for f in world.frames:
        for key, c in sorted(f.contact_forces.items()):
            w.writerow((f.t_start_s, f.t_end_s, key, *c.force_world_n))
    return out.getvalue().encode("utf-8")


_CACHE = {}


def _producer_noiseless(protocol, seed=7):
    if protocol in _CACHE:
        return _CACHE[protocol]
    world, cable, reference = build_case(protocol, {})
    force_model, _ = DUAL_1KHZ_V1.instruments(cable)

    def quiet(ch):
        return replace(ch, noise_sd=(0.0, 0.0, 0.0))

    force_model = replace(force_model, seed=seed, adc_bits=60, left=quiet(force_model.left),
                          right=quiet(force_model.right))
    export = observe_dual_plates(world, force_model)
    rng = random.Random(force_model.seed)
    true_times = [max(0, force_model.clock.true_simulation_time(i, rng)) for i in range(len(export.samples))]
    front = {k: v for k, v in asdict(force_model).items() if k != "clock"}
    manifest = {"operator_notes": json.dumps({"force_front_end": front})}
    ref = dict(reference)
    ref["physics_times_s"] = world.times()
    ref["force_true_sample_times_s"] = true_times
    _CACHE[protocol] = (export, ref, manifest, _support_bytes(world))
    return _CACHE[protocol]


class PlanarReferenceTests(unittest.TestCase):
    def _check(self, protocol, kind):
        export, ref, manifest, support = _producer_noiseless(protocol)
        index = [s.index for s in export.samples]
        out = P.planar_reference(kind, ref, support, manifest, index)
        worst = 0.0
        for side, attr in (("left", "fz_left_n"), ("right", "fz_right_n")):
            produced = [getattr(s, attr) for s in export.samples]
            worst = max(worst, max(abs(a - b) for a, b in zip(out["model"][side], produced)))
        # adc_bits=60 leaves a step of 5000/2**59 N; agreement is at binary64 roundoff level.
        self.assertLess(worst, 1e-6)
        return out

    def test_guided_chain_reproduced(self):
        self._check("guided_vertical", "PLANAR_CONSTRAINED_GUIDE")

    def test_multibody_chain_with_impulses_reproduced(self):
        out = self._check("deadlift", "PLANAR_CABLE_TAUT")
        self.assertGreaterEqual(out["impulse_count"], 1)
        self.assertNotIn("bar_floor", out["routed_contacts"])

    def test_nonzero_moment_gain_is_a_reference_insufficiency(self):
        export, ref, manifest, support = _producer_noiseless("guided_vertical")
        notes = json.loads(manifest["operator_notes"])
        gain = [list(r) for r in notes["force_front_end"]["left"]["gain"]]
        gain[1][2] = 0.01
        notes["force_front_end"]["left"]["gain"] = gain
        with self.assertRaisesRegex(P.ReferenceInsufficient, "REFERENCE_INSUFFICIENT_PLATE_MOMENT"):
            P.planar_reference("PLANAR_CONSTRAINED_GUIDE", ref, support, {"operator_notes": json.dumps(notes)},
                               [0, 1, 2])

    def test_support_row_off_the_frame_grid_refuses(self):
        export, ref, manifest, support = _producer_noiseless("guided_vertical")
        bad = support.replace(b"\n0.0,0.001,", b"\n0.0,0.0015,", 1)
        self.assertNotEqual(bad, support)
        with self.assertRaises(P.ReferenceInsufficient):
            P.planar_reference("PLANAR_CONSTRAINED_GUIDE", ref, bad, manifest, [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
