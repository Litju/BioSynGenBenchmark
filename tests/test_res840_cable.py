import math
import unittest

try:
    import numpy
except ImportError:
    numpy = None

if numpy is not None:
    from biosyngen.i1.instruments import DeviceClock
    from biosyngen.i2.cable_geometry import InclinationModel
    from biosyngen.spatial.cable_observation import SpatialCable, observe_spatial_cable, reconstruct_vertical
    from biosyngen.spatial.plate_observation import ObservationRefused


@unittest.skipIf(numpy is None, "NumPy required for spatial observation")
class SpatialCableTest(unittest.TestCase):
    def observe(self, poses, *, local=(0, 0, 0), retraction=6, clock=None):
        self.angle = InclinationModel(error_bound_rad=0)
        self.cable = SpatialCable((0, 0, 0), local, clock or DeviceClock(.001),
                                  retraction_speed_m_s=retraction)
        return observe_spatial_cable([0, .001], poses, self.cable, self.angle)

    def test_vertical_translation_and_native_drift(self):
        poses = [([0, 0, 1], numpy.eye(3)), ([0, 0, 1.002], numpy.eye(3))]
        result = self.observe(poses, clock=DeviceClock(.001, -.015, 100))
        first, later = result.samples
        self.assertEqual(first.displacement_m, 0)
        self.assertAlmostEqual(later.native_time_s, -.014)
        self.assertAlmostEqual(result.true_times_s[1], .001 / 1.0001)
        self.assertAlmostEqual(later.displacement_m, .0019)

    def test_off_center_rotation_changes_cable_at_fixed_body_origin(self):
        center = [0, 0, 1]
        about_y = [[0, 0, -1], [0, 1, 0], [1, 0, 0]]
        result = self.observe([(center, numpy.eye(3)), (center, about_y)], local=(.1, 0, 0))
        self.assertAlmostEqual(result.samples[0].encoder_length_m, 1.0049)
        self.assertAlmostEqual(result.samples[1].encoder_length_m, 1.1)
        _, (value, lower, upper) = reconstruct_vertical(result, self.cable.encoder_resolution_m, self.angle)
        self.assertNotAlmostEqual(value, 0)
        self.assertLessEqual(lower, .1)
        self.assertGreaterEqual(upper, .1)

    def test_oblique_negative_vertical_projection_and_refusal(self):
        angles = [([3, 0, -4], numpy.eye(3)), ([3, 0, -4], numpy.eye(3))]
        sample = self.observe(angles).samples[0]
        self.assertAlmostEqual(sample.encoder_length_m, 5)
        self.assertAlmostEqual(math.cos(sample.inclination_rad), -.8, places=5)
        with self.assertRaisesRegex(ObservationRefused, "COINCIDENT_ANCHOR_ATTACHMENT"):
            self.observe([([0, 0, 0], numpy.eye(3))] * 2)
        with self.assertRaisesRegex(ObservationRefused, "INVALID_RIGID_ATTACHMENT_POSE"):
            self.observe([([0, 0, 1], -numpy.eye(3))] * 2)

    def test_slack_refuses_derived_coordinate(self):
        result = self.observe([([0, 0, 1], numpy.eye(3)), ([0, 0, .9], numpy.eye(3))], retraction=.01)
        self.assertTrue(result.samples[1].slack)
        with self.assertRaisesRegex(ObservationRefused, "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"):
            reconstruct_vertical(result, self.cable.encoder_resolution_m, self.angle)
