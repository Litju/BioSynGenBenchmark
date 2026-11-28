from dataclasses import asdict
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("numpy"), "spatial cable reference requires NumPy")
class CableReferenceTests(unittest.TestCase):
    def check_fixture(self, *, slack=False):
        from biosyngen.i2.cable_geometry import InclinationModel
        from biosyngen.spatial.cable_observation import SpatialCable, observe_spatial_cable, reconstruct_vertical
        from scripts.res840_cable_reference import cable_reference

        rotation = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        poses = [([0, 0, 2.0], rotation), ([0, 0, 1. if slack else 1.998], rotation)]
        cable = SpatialCable((-.15, .30, 0), (0, .20, 0))
        model = InclinationModel()
        times = [0., .030]
        simulated = observe_spatial_cable(times, poses, cable, model)
        records = [dict(t=t, bar_frame=dict(position=p, rotation=r)) for t, (p, r) in zip(times, poses)]
        spec = dict(attachment_body="barbell", attachment_local_m=list(cable.attachment_local_m),
                    anchor_world_m=list(cable.anchor_world_m), encoder_resolution_m=cable.encoder_resolution_m,
                    retraction_speed_m_s=cable.retraction_speed_m_s, inclination_axis="WORLD_Z_UP",
                    inclination_model=asdict(model), zero=asdict(simulated.samples[0]),
                    derived=None if slack else "derived/vertical.csv")
        raw, angle = [], []
        for reading in simulated.samples:
            base = dict(sample_index=str(reading.index), time_s=str(reading.native_time_s))
            raw.append(dict(base, displacement_m=str(reading.displacement_m)))
            angle.append(dict(base, encoder_length_m=str(reading.encoder_length_m),
                              inclination_rad=str(reading.inclination_rad), slack=str(int(reading.slack))))
        derived = None if slack else [
            dict(row, displacement_m=str(data[0]), lower_m=str(data[1]), upper_m=str(data[2]))
            for row, data in zip(raw, reconstruct_vertical(simulated, cable.encoder_resolution_m, model))
        ]
        reference = dict(frames=records, lpt_true_times_s=simulated.true_times_s)
        return cable_reference, spec, reference, raw, angle, derived

    def test_positive_and_retraction_slack(self):
        for slack in (False, True):
            with self.subTest(slack=slack):
                verify, *fixture = self.check_fixture(slack=slack)
                self.assertIs(verify(*fixture), slack)

    def test_refuses_forged_encoder_angle_or_slack(self):
        for key in ("encoder_length_m", "inclination_rad", "slack"):
            with self.subTest(key=key):
                verify, spec, reference, raw, angle, derived = self.check_fixture()
                angle[-1][key] = "1"
                with self.assertRaisesRegex(ValueError, "RAW_CABLE_REFERENCE_MISMATCH"):
                    verify(spec, reference, raw, angle, derived)

    def test_refuses_widened_interval_and_changed_zero(self):
        verify, spec, reference, raw, angle, derived = self.check_fixture()
        derived[-1]["lower_m"] = "-100"
        with self.assertRaisesRegex(ValueError, "VERTICAL_REFERENCE_MISMATCH"):
            verify(spec, reference, raw, angle, derived)
        spec["zero"]["encoder_length_m"] += .01
        with self.assertRaisesRegex(ValueError, "ACQUIRED_ZERO_MISMATCH"):
            verify(spec, reference, raw, angle, derived)
