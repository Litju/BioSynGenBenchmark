"""Independent raw cable replay for the registered RES-840 observation profile."""

import math
import random

import numpy as np

from biosyngen_benchmark.paired_source import require


def cable_reference(lpt, reference, raw, angle, derived):
    bound, angle_step, seed = .0005, .00001, 93
    count, retract = .0001, 6.
    require(lpt["attachment_body"] == "barbell" and lpt["attachment_local_m"] == [0, .20, 0]
            and lpt["anchor_world_m"] == [-.15, .30, 0] and lpt["encoder_resolution_m"] == count
            and lpt["retraction_speed_m_s"] == retract
            and lpt["inclination_axis"] == "WORLD_Z_UP"
            and lpt["inclination_model"] == dict(error_bound_rad=bound, resolution_rad=angle_step, seed=seed),
            "SPATIAL_CABLE_PROFILE_MISMATCH")
    frames = reference["frames"]
    times = [f["t"] for f in frames]
    samples = reference["lpt_true_times_s"]
    require(len(samples) == len(raw) == len(angle) and len(samples) > 0
            and times[0] <= samples[0] <= samples[-1] <= times[-1]
            and all(a < b for a, b in zip(samples, samples[1:])), "SPATIAL_CABLE_COVERAGE_MISMATCH")
    attachment = np.array([
        [position[i] + .20 * rotation[i][1] - lpt["anchor_world_m"][i] for i in range(3)]
        for position, rotation in ((f["bar_frame"]["position"], f["bar_frame"]["rotation"]) for f in frames)
    ])
    require(attachment.shape == (len(times), 3) and np.isfinite(attachment).all(),
            "SPATIAL_INVALID_REFERENCE_ATTACHMENT")
    coords = np.column_stack([np.interp(samples, times, column) for column in attachment.T])
    noise = random.Random(seed)
    readings, slack = [], False
    previous_spool = math.inf
    previous_time = samples[0]
    for index, ((x, y, z), t, row, measured) in enumerate(zip(coords, samples, raw, angle)):
        length = math.hypot(x, y, z)
        require(length > 0, "SPATIAL_REFERENCE_LENGTH_INVALID")
        spool = length if index == 0 else max(length, previous_spool - retract * (t - previous_time))
        previous_spool, previous_time = spool, t
        encoder = math.floor(spool / count) * count
        tilt = math.atan2(math.hypot(x, y), z) + noise.uniform(-bound, bound)
        inclination = round(tilt / angle_step) * angle_step
        is_slack = spool > length + .5 * count
        if index == 0:
            zero_encoder = encoder
            require(lpt["zero"] == dict(index=0, native_time_s=float(row["time_s"]), encoder_length_m=encoder,
                                       displacement_m=0., inclination_rad=inclination, slack=is_slack),
                    "SPATIAL_ACQUIRED_ZERO_MISMATCH")
        require(int(row["sample_index"]) == index and row["sample_index"] == measured["sample_index"]
                and row["time_s"] == measured["time_s"]
                and float(row["displacement_m"]) == encoder - zero_encoder
                and float(measured["encoder_length_m"]) == encoder
                and float(measured["inclination_rad"]) == inclination
                and measured["slack"] == str(int(is_slack)), "SPATIAL_RAW_CABLE_REFERENCE_MISMATCH")
        slack |= is_slack
        readings.append((encoder * math.cos(inclination), 1.5 * count + encoder * (bound + .5 * angle_step)))

    require(slack == (derived is None) and slack == (lpt["derived"] is None), "SPATIAL_SLACK_DISPOSITION_MISMATCH")
    if slack:
        return True
    require(len(derived) == len(samples), "SPATIAL_DERIVED_COVERAGE_MISMATCH")
    z0 = coords[0][2]
    zero, zero_error = readings[0]
    for index, (row, source, (value, error), point) in enumerate(zip(derived, raw, readings, coords)):
        height = value - zero
        expected = (height, height - error - zero_error, height + error + zero_error) if index else (0., 0., 0.)
        actual = tuple(float(row[name]) for name in ("displacement_m", "lower_m", "upper_m"))
        # Roundoff allowance for projection arithmetic only, far below either instrument resolution.
        tolerance = 32 * math.ulp(max(1.0, abs(value), abs(zero)))
        require(all(row[key] == source[key] for key in ("sample_index", "time_s"))
                and all(abs(a - b) <= tolerance for a, b in zip(actual, expected))
                and actual[1] - tolerance <= point[2] - z0 <= actual[2] + tolerance,
                "SPATIAL_VERTICAL_REFERENCE_MISMATCH")
    return False
