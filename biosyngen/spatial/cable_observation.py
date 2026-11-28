"""Native spatial cable observation from declared rigid attachment poses."""

from dataclasses import dataclass
import math
import random

import numpy as np

from ..i1.instruments import DeviceClock
from ..i2.cable_geometry import CableAngleObservation, CableAngleSample, InclinationModel
from .plate_observation import ObservationRefused


CABLE_CONTRACT = "BSMB-SPATIAL-FIXED-ANCHOR-CABLE-1.0"


@dataclass(frozen=True)
class SpatialCable:
    anchor_world_m: tuple[float, float, float]
    attachment_local_m: tuple[float, float, float]
    clock: DeviceClock = DeviceClock(.001, -.0137, -60.0)
    encoder_resolution_m: float = 1e-4
    retraction_speed_m_s: float = 6.0
    seed: int = 12


def point_world(position, rotation, local):
    """Transform a local offset from the rigid body frame origin."""
    origin, matrix, offset = (np.asarray(value, dtype=float) for value in (position, rotation, local))
    if (origin.shape != (3,) or offset.shape != (3,) or matrix.shape != (3, 3)
            or not all(np.isfinite(value).all() for value in (origin, matrix, offset))
            or not np.allclose(matrix.T @ matrix, np.eye(3), rtol=0, atol=1e-10)
            or not math.isclose(float(np.linalg.det(matrix)), 1, rel_tol=0, abs_tol=1e-10)):
        raise ObservationRefused("INVALID_RIGID_ATTACHMENT_POSE")
    return origin + matrix @ offset


def observe_spatial_cable(times_s, poses, cable, angle=InclinationModel()):
    """Observe linearly reconstructed attachment points on the native clock.

    Poses describe one declared body's origin and body-to-world rotation.
    Inclination is the polar angle to world +Z over [0, pi] before noise.
    Its cosine preserves the sign of the attachment height relative to anchor.
    """
    clock = cable.clock
    resolution, retraction = cable.encoder_resolution_m, cable.retraction_speed_m_s
    if (clock.sample_period_s != .001 or clock.rate_scale <= 0 or clock.jitter_sd_s < 0
            or resolution <= 0 or retraction <= 0 or not all(map(math.isfinite,
                (clock.offset_s, clock.rate_scale, clock.jitter_sd_s, resolution, retraction)))):
        raise ObservationRefused("INVALID_SPATIAL_LPT_ACQUISITION")
    times = np.asarray(times_s, dtype=float)
    if (times.ndim != 1 or len(times) < 2 or times[0] != 0 or not np.isfinite(times).all()
            or np.any(np.diff(times) <= 0)):
        raise ObservationRefused("INVALID_SPATIAL_ATTACHMENT_GRID")
    anchor = np.asarray(cable.anchor_world_m, dtype=float)
    if anchor.shape != (3,) or not np.isfinite(anchor).all():
        raise ObservationRefused("INVALID_CABLE_ANCHOR")
    points = np.asarray([point_world(position, rotation, cable.attachment_local_m) - anchor
                         for position, rotation in poses])
    if points.shape != (len(times), 3):
        raise ObservationRefused("SPATIAL_POSE_COVERAGE_MISMATCH")
    clock_rng, angle_rng = random.Random(cable.seed), random.Random(angle.seed)
    previous, spool, zero = None, None, None
    observed, true_times = [], []
    index = 0
    while True:
        t = max(0.0, clock.true_simulation_time(index, clock_rng))
        if t > times[-1]:
            break
        if previous is not None and t <= previous:
            raise ObservationRefused("NONMONOTONIC_PHYSICAL_ACQUISITION")
        x, y, z = (float(np.interp(t, times, axis)) for axis in points.T)
        length = math.hypot(x, y, z)
        if length == 0:
            raise ObservationRefused("COINCIDENT_ANCHOR_ATTACHMENT")
        tilt = math.atan2(math.hypot(x, y), z)
        tilt += angle_rng.uniform(-angle.error_bound_rad, angle.error_bound_rad)
        tilt = round(tilt / angle.resolution_rad) * angle.resolution_rad
        spool = length if spool is None else max(length, spool - retraction * (t - previous))
        encoder = math.floor(spool / resolution) * resolution
        zero = encoder if zero is None else zero
        observed.append(CableAngleSample(index, clock.nominal_native_time(index), encoder,
                                         encoder - zero, tilt, spool > length + .5 * resolution))
        true_times.append(t)
        previous = t
        index += 1
    if not observed:
        raise ObservationRefused("SPATIAL_LPT_COVERAGE_EMPTY")
    return CableAngleObservation(tuple(observed), tuple(true_times))


def reconstruct_vertical(observation, encoder_resolution_m, angle):
    """Derived height relative to the acquired zero and its model interval."""
    if not observation.samples or not math.isfinite(encoder_resolution_m) or encoder_resolution_m <= 0:
        raise ObservationRefused("INVALID_SPATIAL_VERTICAL_RECONSTRUCTION")
    if any(sample.slack for sample in observation.samples):
        raise ObservationRefused("SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED")
    angle_bound = angle.error_bound_rad + .5 * angle.resolution_rad
    readings = [(value.encoder_length_m * math.cos(value.inclination_rad),
                 1.5 * encoder_resolution_m + value.encoder_length_m * angle_bound)
                for value in observation.samples]
    (zero, zero_error), *rest = readings
    return ((0.0, 0.0, 0.0), *[(value - zero, value - zero - error - zero_error,
                               value - zero + error + zero_error) for value, error in rest])
