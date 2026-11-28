import unittest

try:
    import scipy
except ImportError:
    scipy = None

if scipy is not None:
    from biosyngen.i1.instruments import DeviceClock
    from biosyngen.spatial.force_acquisition import (
        ADC_POSITIVE_LIMIT_N, ADC_STEP_N, acquire_force, analog_bin_average,
    )
    from biosyngen.spatial.plate_observation import ObservationRefused


@unittest.skipIf(scipy is None, "SciPy required for spatial force acquisition")
class SpatialForceAcquisitionTest(unittest.TestCase):
    def test_fractional_bin_boundary_preserves_impulse(self):
        _, analog = analog_bin_average([0, .00035, .001, .002],
                                       [[100, 300], [200, 0], [0, 100]])
        self.assertAlmostEqual(analog[3, 0], 150)
        self.assertAlmostEqual(analog[3, 1], 150)
        self.assertAlmostEqual(sum(analog[:, 0]) / 10_000, .165)
        self.assertAlmostEqual(sum(analog[:, 1]) / 10_000, .205)

    def test_asymmetric_static_adc_drift_gap_and_saturation(self):
        edges = [0, .001, .002, .003]
        samples, times = acquire_force(edges, [[400, 6000]] * 3, DeviceClock(.001, .1, 100),
                                       noise_sd_n=0, drop_indices=(1,))
        self.assertEqual([sample.index for sample in samples], [0, 2, 3])
        self.assertEqual(len(times), 4)
        self.assertAlmostEqual(times[2], .002 / 1.0001)
        self.assertAlmostEqual(samples[1].native_time_s, .102)
        for sample in samples:
            self.assertTrue(sample.saturated)
            self.assertEqual(sample.fz_right_n, ADC_POSITIVE_LIMIT_N)
            self.assertAlmostEqual(sample.fz_left_n, 400, delta=ADC_STEP_N / 2)

    def test_filter_attenuates_alternating_step_force_and_refuses_coarse_grid(self):
        edges = [k / 1000 for k in range(201)]
        samples, _ = acquire_force(edges, [[200 + (-1)**k * 50, 200] for k in range(200)],
                                   noise_sd_n=0)
        self.assertTrue(all(abs(sample.fz_left_n - 200) < 8 for sample in samples[50:]))
        with self.assertRaisesRegex(ObservationRefused, "INVALID_SPATIAL_FORCE_GRID"):
            analog_bin_average([0, .002], [[200, 300]])
