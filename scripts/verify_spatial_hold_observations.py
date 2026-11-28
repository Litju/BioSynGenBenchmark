"""Independent spatial observation checks for the bounded Human V2 pilot."""

import argparse
from bisect import bisect_right
import gzip
import json
import math
from pathlib import Path
import random

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

from biosyngen_benchmark.paired_source import (
    admitted_directory, contained_file, digest, read_rows, require, resolved_clock_fit,
    source_inventory, strict_json, validate_capture,
)
from biosyngen_benchmark.receiving_acceptance import evaluate_receiving
from scripts.res840_observation_contract import (
    CASES, HOLD, RELEASE, require_cases, require_observation_dispositions, require_revision,
)


PROFILE = "BSMB-SPATIAL-HOLD-FORCE-LPT-1.0"
BASE_COLUMNS = ("sample_index", "time_s")


def verify_source(root, case_id):
    source = admitted_directory(root, ("SOURCE", case_id), "SOURCE_ROOT_LINK_REFUSED", "SOURCE_MISSING")
    manifest_path = contained_file(source, "manifest.json", "UNSAFE_SOURCE_PATH")
    manifest = strict_json(manifest_path.read_text(encoding="utf-8"))
    require(manifest["profile_id"] == PROFILE and manifest["case_id"] == case_id,
            "SPATIAL_SOURCE_PROFILE_OR_IDENTITY_MISMATCH")
    paths = {"streams/force.csv", "streams/lpt.csv", "streams/angle.csv"}
    if manifest["lpt"]["derived"] is not None:
        require(manifest["lpt"]["derived"] == "derived/vertical.csv", "SPATIAL_DERIVED_PATH_INVALID")
        paths.add("derived/vertical.csv")
    actual = source_inventory(source)
    require(actual == paths | {"manifest.json", "checksums.sha256"}, "SPATIAL_SOURCE_INVENTORY_MISMATCH")
    sums = {path: digest(contained_file(source, path, "UNSAFE_SOURCE_PATH")) for path in paths | {"manifest.json"}}
    checksums = contained_file(source, "checksums.sha256", "UNSAFE_SOURCE_PATH")
    require(checksums.read_text(encoding="utf-8").splitlines() ==
            [f"{sums[name]}  {name}" for name in sorted(sums)], "SPATIAL_SOURCE_CHECKSUM_MISMATCH")
    records = {f["path"]: f for f in manifest["source_files"]}
    require(set(records) == paths and len(records) == len(manifest["source_files"]) and
            all(records[path]["sha256"] == sums[path] and
                records[path]["byte_length"] == (source / path).stat().st_size for path in paths),
            "SPATIAL_SOURCE_MANIFEST_FILE_MISMATCH")
    diagnostic = admitted_directory(root, ("DIAGNOSTICS", case_id), "DIAGNOSTICS_ROOT_LINK_REFUSED",
                                    "CAPTURE_AUTHORITY_MISSING")
    capture = strict_json(contained_file(diagnostic, "capture_authority.json", "UNSAFE_DIAGNOSTIC_PATH").read_text(
        encoding="utf-8"))
    validate_capture(capture)
    require(capture["source_manifest_sha256"] == sums["manifest.json"], "SPATIAL_CAPTURE_MANIFEST_MISMATCH")
    ref, error = capture["reference_edge_times_s"], capture["capture_error_bound_s"]
    mappings, streams, coverage, gaps = {}, {}, {}, {}
    for kind, columns in (("force", ("force_left_N", "force_right_N")), ("lpt", ("displacement_m",))):
        path = f"streams/{kind}.csv"
        require(capture["recording_hashes"][kind] == sums[path], "CAPTURE_STREAM_HASH_MISMATCH")
        clock = manifest[kind]["timebase"]
        require(clock["clock_id"] == capture["devices"][kind]["clock_id"] == kind
                and clock["nominal_sampling_rate_hz"] == 1000, "SPATIAL_NATIVE_CLOCK_IDENTITY_MISMATCH")
        rows = read_rows(source / path, BASE_COLUMNS + columns)
        indices, native = [int(row["sample_index"]) for row in rows], [float(row["time_s"]) for row in rows]
        require(indices[0] >= 0 and all(j > i and abs((b - a) - (j - i) * .001) <= 1e-10
                for i, j, a, b in zip(indices, indices[1:], native, native[1:])), "INVALID_SPATIAL_NATIVE_GRID")
        edges = capture["devices"][kind]["edge_native_times_s"]
        scale, offset, lo, hi = resolved_clock_fit(edges, ref, error)
        require(all(abs(offset + scale * x - y) <= 2 * error * hi + 1e-12
                    for x, y in zip(edges[1:-1], ref[1:-1])), "HELD_OUT_CAPTURE_RESIDUAL")
        require(edges[0] - error <= native[0] < native[-1] <= edges[-1] + error, "CLOCK_SAMPLES_OUTSIDE_FIT_WINDOW")
        bound = (hi - lo) * max(abs(t - edges[0]) for t in (native[0], native[-1])) + 2 * error * hi
        require(bound < .0005, "CLOCK_MAPPING_UNCERTAINTY_UNRESOLVED")
        mappings[kind] = (scale, offset, bound)
        coverage[kind] = (offset + scale * native[0], offset + scale * native[-1])
        gaps[kind] = indices[-1] - indices[0] + 1 - len(rows)
        streams[kind] = rows
    require(max(t[0] for t in coverage.values()) < min(t[1] for t in coverage.values()), "NO_CLOCK_OVERLAP")
    require(manifest["sample_jitter"] == "ZERO", "REFUSED_UNBOUNDED_SAMPLE_JITTER")
    return source, manifest, streams, mappings, gaps


def qualify(root, case_id, expected_source=None):
    source, manifest, streams, mappings, gaps = verify_source(root, case_id)
    if expected_source is not None:
        require(all(manifest["world"][key] == value for key, value in expected_source.items()),
                "SPATIAL_SOURCE_REVISION_MISMATCH")
    truth = admitted_directory(root, ("TRUTH", case_id), "TRUTH_ROOT_LINK_REFUSED", "TRUTH_MISSING")
    reference_path = contained_file(truth, "reference.json.gz", "UNSAFE_TRUTH_PATH")
    checksums = contained_file(truth, "checksums.sha256", "UNSAFE_TRUTH_PATH")
    require(checksums.read_text(encoding="utf-8").splitlines() ==
            [f"{digest(reference_path)}  reference.json.gz"], "SPATIAL_TRUTH_HASH_MISMATCH")
    with gzip.open(reference_path, "rt", encoding="utf-8") as stream:
        reference = strict_json(stream.read())
    require(reference["source_manifest_sha256"] == digest(source / "manifest.json"), "SPATIAL_TRUTH_SOURCE_MISMATCH")
    mechanics = mechanics_reference(case_id, reference)
    for kind, rows in streams.items():
        scale, offset, bound = mappings[kind]
        samples = reference[f"{kind}_true_times_s"]
        require(all(abs(offset + scale * float(row["time_s"]) - samples[int(row["sample_index"])]) <= bound + 1e-12
                    for row in rows), "SPATIAL_CLOCK_REFERENCE_MISMATCH")
    impulses = force_reference(manifest, reference, streams["force"])
    lpt = manifest["lpt"]
    angle = read_rows(source / "streams/angle.csv", BASE_COLUMNS + ("encoder_length_m", "inclination_rad", "slack"))
    require(len(angle) == len(streams["lpt"]), "SPATIAL_ANGLE_COVERAGE_MISMATCH")
    p0 = float(lpt["zero"]["encoder_length_m"])
    slack = any(row["slack"] == "1" for row in angle)
    require(slack == (lpt["derived"] is None), "SPATIAL_SLACK_DISPOSITION_MISMATCH")
    for a, raw in zip(angle, streams["lpt"]):
        require(all(a[k] == raw[k] for k in BASE_COLUMNS) and a["slack"] in ("0", "1") and
                abs(float(a["encoder_length_m"]) - p0 - float(raw["displacement_m"])) <= 1e-12,
                "SPATIAL_ENCODER_LINEAGE_MISMATCH")
    if not slack:
        frames = reference["frames"]
        local, anchor = lpt["attachment_local_m"], lpt["anchor_world_m"]
        times = [f["t"] for f in frames]
        heights = [f["bar_frame"]["position"][2] - anchor[2] +
                   sum(a * b for a, b in zip(f["bar_frame"]["rotation"][2], local)) for f in frames]
        samples = reference["lpt_true_times_s"]

        def height(t):
            i = min(len(times) - 2, bisect_right(times, t) - 1)
            return heights[i] + (t - times[i]) * (heights[i + 1] - heights[i]) / (times[i + 1] - times[i])

        zero = p0 * math.cos(float(lpt["zero"]["inclination_rad"]))
        z0 = height(samples[0])
        derived = read_rows(source / lpt["derived"], BASE_COLUMNS + ("displacement_m", "lower_m", "upper_m"))
        require(len(derived) == len(angle), "SPATIAL_DERIVED_COVERAGE_MISMATCH")
        for row, a in zip(derived, angle):
            observed = float(a["encoder_length_m"]) * math.cos(float(a["inclination_rad"])) - zero
            truth_z = height(samples[int(row["sample_index"])]) - z0
            require(all(row[k] == a[k] for k in BASE_COLUMNS) and
                    abs(float(row["displacement_m"]) - observed) <= 1e-12 and
                    float(row["lower_m"]) <= truth_z <= float(row["upper_m"]),
                    "SPATIAL_VERTICAL_REFERENCE_MISMATCH")
    return {"case": case_id, "source": "PASS", "clock": "BOUNDED_CAPTURE_MAPPING", "gaps": gaps,
            "derived_vertical": "SLACK_REFUSED" if slack else "MODEL_INTERVAL_CONTAINS_REFERENCE",
            "force": "INDEPENDENT_TRANSDUCER_REPLAY_PASS", "plate_impulses_N_s": impulses,
            "mechanics": mechanics}


def mechanics_reference(case_id, reference):
    require(case_id in CASES, "SPATIAL_UNREGISTERED_CASE")
    frames = reference["frames"]

    def dynamic(window):
        # Static equilibrium is qualified separately for this fixture. Recompute every dynamic clause.
        result = evaluate_receiving(window, .001, "STATIC_PREREQUISITE_EXTERNAL")
        require("failures" in result, "SPATIAL_MECHANICS_EVIDENCE_INVALID")
        failures = [item for item in result["failures"] if item["outcome"] != "STATIC_NOT_CERTIFIED"]
        return failures, result["evidence"]["first_events"]

    failures, events = dynamic(frames)
    mechanics = failures[0]["outcome"] if failures else HOLD
    require(mechanics == CASES[case_id] == reference["mechanics_outcome"], "SPATIAL_MECHANICS_OUTCOME_MISMATCH")
    require(json.dumps(failures, sort_keys=True) == json.dumps(reference["mechanics_refusals"], sort_keys=True),
            "SPATIAL_MECHANICS_FAILURE_EVIDENCE_MISMATCH")
    if case_id == RELEASE:
        release_s = 1.0
        require(reference["controls"]["release_at_s"] == release_s, "SPATIAL_RELEASE_SCHEDULE_MISMATCH")
        initial, _ = dynamic([frame for frame in frames if frame["t"] <= release_s])
        require(not initial, "SPATIAL_RELEASE_INITIAL_HOLD_REFUSED")
        require(any(event["code"] == "GRASP_SLIP" and event["reason"] == "CONTACT_LOST"
                    and event["t_s"] > release_s for event in events), "SPATIAL_RELEASE_CONTACT_LOSS_MISSING")
    return mechanics


def force_reference(manifest, reference, rows):
    spec = manifest["force"]
    frames = reference["frames"]
    times = np.array([frame["t"] for frame in frames])
    dt = np.diff(times)
    require(np.allclose(dt, .001, rtol=0, atol=1e-12), "SPATIAL_HOLD_REFERENCE_GRID_UNSUPPORTED")
    plates = spec["plates"]
    force = []
    for frame in frames[:-1]:
        channels = [0., 0.]
        for c in frame["contacts"]:
            if "floor" not in (c["geom1"], c["geom2"]):
                continue
            vertical = c["force_on_body2"][2] * (1 if c["geom1"] == "floor" else -1)
            if not vertical:
                continue
            x, y, _ = c["point"]
            for index, plate in enumerate(plates):
                if plate["x_extent_m"][0] < x < plate["x_extent_m"][1] and plate["y_extent_m"][0] < y < plate["y_extent_m"][1]:
                    channels[index] += vertical
        force.append(channels)
    # The registered hold cadence is exactly ten analog bins per solver step.
    # This independent route uses replication and SciPy's SOS design, with no
    # producer acquisition code or protected producer routing ledger.
    analog = np.repeat(force, 10, axis=0)
    sos = butter(2, spec["filter_cutoff_hz"], fs=10_000, output="sos")
    grid = (np.arange(len(analog)) + .5) / 10_000
    filtered = [sosfilt(sos, values, zi=sosfilt_zi(sos) * values[0])[0] for values in analog.T]
    impulse = dt @ np.asarray(force)
    require(np.allclose(impulse, np.sum(analog, axis=0) / 10_000, rtol=1e-12, atol=1e-10),
            "SPATIAL_FORCE_IMPULSE_MISMATCH")
    truth = reference["force_true_times_s"]
    observed = {int(row["sample_index"]): row for row in rows}
    saturated = []
    noise_rng = random.Random(12)
    for index, t in enumerate(truth):
        raw = [float(np.interp(t, grid, channel)) + noise_rng.gauss(0, spec["noise_sd_n"]) for channel in filtered]
        lo, hi = spec["adc_limits_n"]
        step = spec["adc_step_n"]
        if index in observed:
            row = observed[index]
            if any(not lo <= sample <= hi for sample in raw):
                saturated.append(index)
            for value, key in zip(raw, ("force_left_N", "force_right_N")):
                quantized = round(max(lo, min(hi, value)) / step) * step
                require(float(row[key]) == quantized, "SPATIAL_FORCE_REFERENCE_MISMATCH")
    require(saturated == spec["saturation_indices"], "SPATIAL_FORCE_SATURATION_MISMATCH")
    return impulse.tolist()


def verify_run(root):
    run_path = contained_file(root, "run.json", "UNSAFE_SPATIAL_RUN_PATH")
    run = strict_json(run_path.read_text(encoding="utf-8"))
    require_revision(run["source"])
    require_cases(run["cases"])
    report = [qualify(root, case["case"], run["source"]) for case in run["cases"]]
    require_observation_dispositions(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = verify_run(args.root)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
