"""Produce bounded development observations of the RES-624 holding cases."""

import argparse
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

import mujoco
import numpy
import scipy

from biosyngen.i1.instruments import DeviceClock
from biosyngen.i2.cable_geometry import InclinationModel
from biosyngen.i2.paired_export import seal, sha, timebase, trigger_evidence, write_csv, write_json
from biosyngen.spatial import CLAIM_CEILINGS
from biosyngen.spatial.cable_observation import CABLE_CONTRACT, SpatialCable, observe_spatial_cable, reconstruct_vertical
from biosyngen.spatial.force_acquisition import (
    ADC_POSITIVE_LIMIT_N, ADC_RANGE_N, ADC_STEP_N, ANALOG_RATE_HZ, CUTOFF_HZ, FORCE_CONTRACT, acquire_force,
)
from biosyngen.spatial.model_v2 import MODEL_ID, MODEL_VERSION, build_mjcf_v2
from biosyngen.spatial.plate_observation import PLATE_CONTRACT, ObservationRefused, PlateSurface, route_contacts
from biosyngen.spatial.receiving_grasp_v2 import build_certified_candidate
from biosyngen_benchmark.receiving_acceptance import evaluate_receiving
from scripts.res624_receiving_campaign import cases, run_case


PROFILE = "BSMB-SPATIAL-HOLD-FORCE-LPT-1.0"
CASES = {"nominal_0p3s_red_window", "bar_push_40N_50ms", "pelvis_push_60N_100ms", "finger_release_at_1s"}
PLATES = (PlateSurface("left", "floor", (-.5, .8), (0, .5)),
          PlateSurface("right", "floor", (-.5, .8), (-.5, 0)))
FORCE_CLOCK = DeviceClock(.001, .0021, 35.0)
CABLE = SpatialCable((-.15, .30, 0), (0, .20, 0))
ANGLE = InclinationModel()


def export_case(root, name, frames, static, plant, controls, source_revision):
    m = plant.model
    floor = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "floor")
    if (floor < 0 or m.geom_type[floor] != mujoco.mjtGeom.mjGEOM_PLANE or m.geom_bodyid[floor] != 0
            or not numpy.array_equal(m.geom_pos[floor], [0, 0, 0])
            or not numpy.array_equal(m.geom_quat[floor], [1, 0, 0, 0])):
        raise ObservationRefused("UNQUALIFIED_PLATE_SUPPORT_GEOMETRY")
    times = [frame["t"] for frame in frames]
    system = {body["name"] for body in frames[0]["bodies"]}
    feet = {f"{side}_{part}" for side in ("l", "r") for part in ("foot", "forefoot", "toes")}
    routing = [route_contacts(frame["contacts"], PLATES, system_bodies=system, foot_bodies=feet)
               for frame in frames[:-1]]
    loads = [[-frame["force_on_plate_world_n"][side][2] for side in ("left", "right")] for frame in routing]
    force, force_true = acquire_force(times, loads, FORCE_CLOCK)
    poses = [(frame["bar_frame"]["position"], frame["bar_frame"]["rotation"]) for frame in frames]
    lpt = observe_spatial_cable(times, poses, CABLE, ANGLE)
    try:
        vertical = reconstruct_vertical(lpt, CABLE.encoder_resolution_m, ANGLE)
    except ObservationRefused as exc:
        if str(exc) != "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED":
            raise
        vertical = None
    outcome = evaluate_receiving(frames, m.opt.timestep, static["verdict"])
    held = outcome["outcome"] == "RECEIVING_HOLD_QUALIFIED"
    release = controls.get("release_at_s")
    if release is None:
        if not held:
            raise ObservationRefused(f"MECHANICS_HOLD_REFUSED:{outcome['reason']}")
    else:
        before = evaluate_receiving([f for f in frames if f["t"] <= release], m.opt.timestep, static["verdict"])
        lost_contact = any(f["outcome"] == "GRASP_SLIP" and f["reason"] == "CONTACT_LOST"
                           for f in outcome["failures"])
        if held or before["outcome"] != "RECEIVING_HOLD_QUALIFIED" or not lost_contact:
            raise ObservationRefused("RELEASE_FALSIFIER_EXPECTATION_NOT_MET")

    source = root / "SOURCE" / name
    write_csv(source / "streams/force.csv", ("sample_index", "time_s", "force_left_N", "force_right_N"),
              ((s.index, s.native_time_s, s.fz_left_n, s.fz_right_n) for s in force))
    write_csv(source / "streams/lpt.csv", ("sample_index", "time_s", "displacement_m"),
              ((s.index, s.native_time_s, s.displacement_m) for s in lpt.samples))
    write_csv(source / "streams/angle.csv", ("sample_index", "time_s", "encoder_length_m", "inclination_rad", "slack"),
              ((s.index, s.native_time_s, s.encoder_length_m, s.inclination_rad, int(s.slack)) for s in lpt.samples))
    if vertical is not None:
        write_csv(source / "derived/vertical.csv", ("sample_index", "time_s", "displacement_m", "lower_m", "upper_m"),
                  ((s.index, s.native_time_s, *value) for s, value in zip(lpt.samples, vertical)))
    capture = trigger_evidence({"force": FORCE_CLOCK, "lpt": CABLE.clock}, times[-1],
                               {stream: sha(source / f"streams/{stream}.csv") for stream in ("force", "lpt")})
    source_metadata = {
        "profile_id": PROFILE, "case_id": name, "claim_ceilings": CLAIM_CEILINGS,
        "world": {**source_revision, "model_id": MODEL_ID, "model_version": MODEL_VERSION,
                  "mjcf_sha256": hashlib.sha256(build_mjcf_v2(plant.spec).encode()).hexdigest(),
                  "mujoco": mujoco.__version__, "numpy": numpy.__version__, "scipy": scipy.__version__,
                  "timestep_s": m.opt.timestep, "integrator": int(m.opt.integrator),
                  "solver": int(m.opt.solver), "cone": int(m.opt.cone), "solver_tolerance": float(m.opt.tolerance)},
        "force": {"contract": FORCE_CONTRACT, "timebase": timebase(FORCE_CLOCK, "force"),
                  "quantity": "NEGATED_VERTICAL_CONTACT_FORCE_ON_PLATE", "frame": "WORLD_Z_UP", "unit": "N",
                  "processing": "MANUFACTURED_TRANSDUCER_FILTER_AND_ADC",
                  "saturation_indices": [s.index for s in force if s.saturated],
                  "analog_rate_hz": ANALOG_RATE_HZ, "filter_cutoff_hz": CUTOFF_HZ, "noise_sd_n": .15,
                  "adc_limits_n": [-ADC_RANGE_N, ADC_POSITIVE_LIMIT_N], "adc_step_n": ADC_STEP_N,
                  "plates": [asdict(plate) for plate in PLATES], "routing": PLATE_CONTRACT},
        "lpt": {"contract": CABLE_CONTRACT, "timebase": timebase(CABLE.clock, "lpt"), "unit": "m",
                "attachment_body": "barbell", "attachment_local_m": CABLE.attachment_local_m,
                "anchor_world_m": CABLE.anchor_world_m, "quantity": "RELATIVE_ENCODER_CABLE_LENGTH",
                "zero": asdict(lpt.samples[0]), "encoder_resolution_m": CABLE.encoder_resolution_m,
                "retraction_speed_m_s": CABLE.retraction_speed_m_s, "inclination_model": asdict(ANGLE),
                "inclination_axis": "WORLD_Z_UP", "derived": "derived/vertical.csv" if vertical is not None else None,
                "derived_refusal": None if vertical is not None else "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"},
        "clock_capture_contract": capture["contract_id"], "sample_jitter": "ZERO",
        "impact_peak_rfd_transient_bandwidth": "NOT_EVALUABLE",
    }
    seal(source, source_metadata)
    source_manifest = sha(source / "manifest.json")
    write_json(root / "DIAGNOSTICS" / name / "capture_authority.json",
               {**capture, "source_manifest_sha256": source_manifest})
    truth = root / "TRUTH" / name
    truth.mkdir(parents=True, exist_ok=False)
    reference = {"source_manifest_sha256": source_manifest, "frames": frames,
                 "force_true_times_s": force_true, "lpt_true_times_s": lpt.true_times_s,
                 "force_clock": asdict(FORCE_CLOCK), "lpt_clock": asdict(CABLE.clock),
                 "routing": routing, "mechanics_outcome": outcome["outcome"],
                 "mechanics_refusals": outcome["failures"], "controls": controls,
                 "static_witness": {"qpos": static["qpos"], **{
                     key: static["certificate"][key] for key in ("contact_forces", "actuator_force", "equality_force")
                 }}}
    payload = json.dumps(reference, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    with (truth / "reference.json.gz").open("xb") as stream:
        stream.write(gzip.compress(payload, mtime=0))
    (truth / "checksums.sha256").write_text(f"{sha(truth / 'reference.json.gz')}  reference.json.gz\n",
                                          encoding="utf-8", newline="\n")
    return {"case": name, "source_manifest_sha256": source_manifest, "mechanics": outcome["outcome"],
            "force_count": len(force), "lpt_count": len(lpt.samples),
            "vertical_status": "DERIVED" if vertical is not None else "SLACK_REFUSED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    revision = {key: subprocess.check_output(["git", "rev-parse", ref], text=True).strip()
                for key, ref in (("commit", "HEAD"), ("tree", "HEAD^{tree}"))}
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        parser.error("run with a clean source tree so the revision identifies the generator")
    args.out.mkdir(parents=True, exist_ok=False)
    plant, _, static, _ = build_certified_candidate()
    nominal = {"qpos": plant.data.qpos.tolist(), "actuator_force": static["certificate"]["actuator_force"]}
    results = []
    for name, spec, modifier, duration, controls in cases():
        if name in CASES:
            frames, static, plant = run_case(name, spec, modifier, duration, controls, nominal, bind_static=True)
            result = export_case(args.out, name, frames, static, plant, controls, revision)
            results.append(result)
            print(json.dumps(result), flush=True)
    write_json(args.out / "run.json", {"source": revision, "cases": results})


if __name__ == "__main__":
    main()
