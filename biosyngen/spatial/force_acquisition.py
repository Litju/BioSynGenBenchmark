"""Band-limited transducer hypothesis for resolved spatial plate loads."""

from dataclasses import dataclass
import math
import random

import numpy as np
from scipy.signal import lfilter, lfilter_zi

from ..i1.instruments import DeviceClock, butterworth2_coefficients
from .plate_observation import ObservationRefused


FORCE_CONTRACT = "BSMB-SPATIAL-FORCE1000-INTERVAL-1.0"
ANALOG_RATE_HZ = 10_000
CUTOFF_HZ = 100
ADC_RANGE_N = 5000
ADC_STEP_N = ADC_RANGE_N / 32768
ADC_POSITIVE_LIMIT_N = ADC_RANGE_N - ADC_STEP_N


@dataclass(frozen=True)
class SpatialForceSample:
    index: int
    native_time_s: float
    fz_left_n: float
    fz_right_n: float
    saturated: bool


def analog_bin_average(edges_s, force_n):
    """Integrate the declared constant-per-step force over each analog bin."""
    edges, forces = np.asarray(edges_s, dtype=float), np.asarray(force_n, dtype=float)
    if edges.ndim != 1 or len(edges) < 2 or forces.shape != (len(edges) - 1, 2):
        raise ObservationRefused("INVALID_SPATIAL_FORCE_GRID")
    dt = np.diff(edges)
    if (edges[0] != 0 or not np.isfinite(edges).all() or np.any(dt <= 0)
            or np.any(dt > .001 + 1e-12) or not np.isfinite(forces).all() or np.any(forces < 0)):
        raise ObservationRefused("INVALID_SPATIAL_FORCE_GRID")
    bins = round(edges[-1] * ANALOG_RATE_HZ)
    if bins < 2 or not math.isclose(edges[-1], bins / ANALOG_RATE_HZ, rel_tol=0, abs_tol=1e-12):
        raise ObservationRefused("SPATIAL_FORCE_WINDOW_NOT_ANALOG_ALIGNED")
    bin_edges = np.linspace(0, edges[-1], bins + 1)
    impulse = np.vstack((np.zeros(2), np.cumsum(dt[:, None] * forces, axis=0)))
    resampled = np.column_stack([np.interp(bin_edges, edges, channel) for channel in impulse.T])
    return (bin_edges[:-1] + bin_edges[1:]) * .5, np.diff(resampled, axis=0) * ANALOG_RATE_HZ


def acquire_force(edges_s, force_n, clock=DeviceClock(.001, .0021, 35.0), *,
                  seed=11, noise_sd_n=.15, drop_indices=()):
    """One shared FORCE clock for both plates, independent of the LPT clock.

    The fine grid integrates a force hold. It carries no solved 10 kHz force
    detail. A causal 100 Hz Butterworth filters the reconstructed bin means;
    its DC initial state assumes the first observed load was established.
    True sample times remain evaluator-side.
    """
    if (clock.sample_period_s != .001 or abs(clock.drift_ppm) > 500 or clock.jitter_sd_s < 0
            or noise_sd_n < 0 or not all(map(math.isfinite,
                (clock.offset_s, clock.drift_ppm, clock.jitter_sd_s, noise_sd_n)))):
        raise ObservationRefused("INVALID_SPATIAL_FORCE_ACQUISITION")
    if any(type(index) is not int or index < 0 for index in drop_indices):
        raise ObservationRefused("INVALID_FORCE_GAP_INDEX")
    bins, analog = analog_bin_average(edges_s, force_n)
    b, a = butterworth2_coefficients(CUTOFF_HZ, ANALOG_RATE_HZ)
    initial = lfilter_zi(b, a)
    filtered = [lfilter(b, a, channel, zi=initial * channel[0])[0] for channel in analog.T]
    clock_rng, noise_rng = random.Random(seed), random.Random(seed + 1)
    samples, truth = [], []
    index = 0
    while True:
        t = max(0.0, clock.true_simulation_time(index, clock_rng))
        if t >= edges_s[-1]:
            break
        if truth and t <= truth[-1]:
            raise ObservationRefused("NONMONOTONIC_PHYSICAL_ACQUISITION")
        truth.append(t)
        measured = [float(np.interp(t, bins, channel)) + noise_rng.gauss(0, noise_sd_n)
                    for channel in filtered]
        saturated = any(not -ADC_RANGE_N <= value <= ADC_POSITIVE_LIMIT_N for value in measured)
        adc = [round(max(-ADC_RANGE_N, min(ADC_POSITIVE_LIMIT_N, value)) / ADC_STEP_N) * ADC_STEP_N
               for value in measured]
        samples.append(SpatialForceSample(index, clock.nominal_native_time(index), *adc, saturated))
        index += 1
    omitted = set(drop_indices)
    if omitted - set(range(index)) or len(omitted) != len(drop_indices) or index == len(omitted):
        raise ObservationRefused("INVALID_FORCE_GAP_INDEX")
    return tuple(sample for sample in samples if sample.index not in omitted), tuple(truth)
