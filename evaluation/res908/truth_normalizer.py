"""RES-908 truth-reference normalizer (protected layouts -> comparison inputs). Version 1.0.

This module interprets the registered truth-reference documents. Every key name and formula is taken
from the producer writer code cited in WRITER_CODE_REFS; nothing is guessed. The module never reads
TRUTH itself: it receives the verified bytes of catalog roles from evaluate_v2.load_protected_reference.

Output: a NormalizedReference dict exposing only what the v2 comparisons need, with an explicit
comparability label per comparison. Phase B refuses any comparison whose label is not COMPARABLE.
Pure Python (json, gzip, bisect, hashlib); no Plate2Bar and no BioSynGen import.
"""

from bisect import bisect_right
import gzip
import hashlib
import json

NORMALIZER_ID = "RES908-TRUTH-NORMALIZER"
NORMALIZER_VERSION = "1.1"

COMPARABLE = "COMPARABLE"
MODEL_MISMATCH = "MODEL_DOMAIN_MISMATCH_NOT_COMPARED"
NOT_APPLICABLE = "NOT_APPLICABLE"
NOT_WRITTEN = "NOT_WRITTEN"

PLANAR_KINDS = ("PLANAR_CONSTRAINED_GUIDE", "PLANAR_CONSTRAINED_GUIDE_JITTER", "PLANAR_CABLE_TAUT", "PLANAR_CABLE_SLACK")
SPATIAL_KINDS = ("SPATIAL_HOLD", "SPATIAL_RELEASE")

# Writer references, file:line, as read from the producer code at this normalizer version.
WRITER_CODE_REFS = {
    "planar.reference.json": [
        "biosyngen/i2/paired_export.py:318-325 (write_json truth/reference.json: reference_attachment, physics_times_s, lpt_true_sample_times_s, force_true_sample_times_s, clocks)",
        "biosyngen/i2/paired_export.py:34-36 (write_json: sorted keys, plain JSON)",
        "biosyngen/i2/paired_export.py:116 (guided attachment_vertical_m = guide displacement)",
        "biosyngen/i2/paired_export.py:115 (guided events)",
        "biosyngen/i2/paired_export.py:162 (cable attachment_vertical_m = world z of attachment over world.states())",
        "biosyngen/i2/paired_export.py:291 (SOURCE operator_notes force_front_end: public noise_sd)",
        "biosyngen/i2/paired_export.py:345-346 (truth checksums.sha256 lines: sha  name)",
    ],
    "planar.clock": ["biosyngen/i1/instruments.py:53-64 (DeviceClock, rate_scale = 1 + drift_ppm*1e-6)"],
    "planar.interpolation": ["biosyngen/i2/cable_geometry.py (observe_cable_angle: linear interpolation of states over times, bisect_right)"],
    "spatial.reference.json.gz": [
        "scripts/export_spatial_hold_observations.py:116-120 (reference: frames, force_true_times_s, lpt_true_times_s, force_clock, lpt_clock, controls)",
        "scripts/export_spatial_hold_observations.py:125-126 (gzip.compress(payload, mtime=0))",
        "scripts/export_spatial_hold_observations.py:127-128 (truth checksums.sha256: sha  reference.json.gz)",
        "scripts/export_spatial_hold_observations.py:101-102 (SOURCE manifest lpt.attachment_local_m, lpt.anchor_world_m: public, bound by source_manifest_sha256)",
        "scripts/export_spatial_hold_observations.py:63 (controls release_at_s)",
    ],
    "spatial.point": ["biosyngen/spatial/cable_observation.py:27-35 (point_world = origin + matrix @ local)"],
    "spatial.interpolation": ["biosyngen/spatial/cable_observation.py:38-75 (np.interp of poses over frame times)"],
    "spatial.force": ["scripts/export_spatial_hold_observations.py:44-46 (loads from routing); biosyngen/spatial/force_acquisition.py (filtered model NOT written to the reference)"],
}

# Comparability by package kind. Labels are the only thing Phase B reads.
COMPARABILITY = {
    "PLANAR_CONSTRAINED_GUIDE": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": NOT_APPLICABLE,
        "FORCE_STATS_B_MODEL": MODEL_MISMATCH,
        "EVENT_BRACKET_B": COMPARABLE,
    },
    "PLANAR_CONSTRAINED_GUIDE_JITTER": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": NOT_APPLICABLE,
        "FORCE_STATS_B_MODEL": MODEL_MISMATCH,
        "EVENT_BRACKET_B": COMPARABLE,
    },
    "PLANAR_CABLE_TAUT": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": COMPARABLE,
        "FORCE_STATS_B_MODEL": MODEL_MISMATCH,
        "EVENT_BRACKET_B": NOT_WRITTEN,
    },
    "PLANAR_CABLE_SLACK": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": NOT_APPLICABLE,
        "FORCE_STATS_B_MODEL": MODEL_MISMATCH,
        "EVENT_BRACKET_B": NOT_WRITTEN,
    },
    "SPATIAL_HOLD": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": COMPARABLE,
        "FORCE_STATS_B_MODEL": COMPARABLE,
        "EVENT_BRACKET_B": NOT_APPLICABLE,
    },
    "SPATIAL_RELEASE": {
        "CLOCK_CONTAINMENT_B": COMPARABLE,
        "CABLE_CONTAINMENT_B": COMPARABLE,
        "FORCE_STATS_B_MODEL": COMPARABLE,
        "EVENT_BRACKET_B": NOT_APPLICABLE,
        "RELEASE_WINDOW_B": COMPARABLE,
    },
}

ROLES_BY_KIND = {
    "PLANAR_CONSTRAINED_GUIDE": ("truth-checksums", "truth-reference", "truth-support-intervals"),
    "PLANAR_CONSTRAINED_GUIDE_JITTER": ("truth-checksums", "truth-reference", "truth-support-intervals"),
    "PLANAR_CABLE_TAUT": ("truth-checksums", "truth-context-qualification", "truth-mechanics-submission",
                          "truth-model-events", "truth-reference", "truth-support-intervals"),
    "PLANAR_CABLE_SLACK": ("truth-checksums", "truth-context-qualification", "truth-mechanics-submission",
                           "truth-model-events", "truth-reference", "truth-support-intervals"),
    "SPATIAL_HOLD": ("truth-reference", "truth-checksums"),
    "SPATIAL_RELEASE": ("truth-reference", "truth-checksums"),
}


class NormalizationRefused(RuntimeError):
    """The truth-reference document does not have the layout the producer writer defines."""


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def parse_checksums(data):
    """Parse 'sha  name' lines as written by export_case (paired_export.py:345-346, spatial 127-128)."""
    out = {}
    for line in data.decode("utf-8").splitlines():
        if not line:
            continue
        digest, name = line.split("  ", 1)
        if len(digest) != 64 or name in out:
            raise NormalizationRefused("malformed checksums line")
        out[name] = digest
    return out


def _decode_reference(entry):
    raw = entry["bytes"]
    if entry["media_type"] in ("application/gzip", "application/x-gzip"):
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def _check_checksums(files, case_id):
    """Every catalog file must be TRUTH/<case_id>/<name> and its digest must match the producer's checksum listing.

    The producer writes bare names in checksums.sha256 (paired_export.py:345-346; spatial script 127-128).
    The catalog path is the explicit TRUTH/<case_id>/<name>. The basename is the only key matched.
    """
    if "truth-checksums" not in files:
        raise NormalizationRefused("truth-checksums role missing")
    listed = parse_checksums(files["truth-checksums"]["bytes"])
    prefix = f"TRUTH/{case_id}/"
    checked = []
    for role, entry in files.items():
        path = entry["name"]
        if not path.startswith(prefix) or "/" in path[len(prefix):]:
            raise NormalizationRefused(f"{role}: catalog path {path} is not {prefix}<file>")
        base = path[len(prefix):]
        if role == "truth-checksums":
            continue
        if base not in listed:
            raise NormalizationRefused(f"{base} not listed in truth checksums")
        if listed[base] != entry["sha256"] or _sha(entry["bytes"]) != entry["sha256"]:
            raise NormalizationRefused(f"{base} digest differs from truth checksums")
        checked.append(base)
    return {"checked_files": sorted(checked), "listed": sorted(listed)}


def acquired_zero_index(kind, manifest):
    """Index of the acquired encoder zero declared in public SOURCE (spatial: lpt.zero.index; planar: operator_notes)."""
    if kind in SPATIAL_KINDS:
        return int(manifest["lpt"]["zero"]["index"])
    return int(json.loads(manifest["operator_notes"])["observed_encoder_zero_sample_index"])


def adc_declaration(kind, manifest):
    """(adc_step_N, saturation_indices) declared in public SOURCE. FORCE channel FZ is used for planar."""
    if kind in SPATIAL_KINDS:
        f = manifest["force"]
        return float(f["adc_step_n"]), [int(i) for i in f["saturation_indices"]]
    notes = json.loads(manifest["operator_notes"])
    fe = notes["force_front_end"]
    step = float(fe["adc_range"][1]) / 2 ** (int(fe["adc_bits"]) - 1)
    return step, [int(i) for i in notes["force_saturated_sample_indices"]]


def _rate(drift_ppm):
    return 1.0 + float(drift_ppm) * 1e-6  # DeviceClock.rate_scale, i1/instruments.py:60-61


def _clock(doc):
    return {"offset_s": float(doc["offset_s"]), "drift_ppm": float(doc["drift_ppm"]),
            "rate_scale": _rate(doc["drift_ppm"]), "sample_period_s": float(doc["sample_period_s"]),
            "jitter_sd_s": float(doc["jitter_sd_s"])}


def _interp(times, values, t):
    """Linear interpolation as observe_cable_angle/observe_spatial_cable evaluate it (ends clamped)."""
    n = len(times)
    if t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    k = max(0, min(n - 2, bisect_right(times, t) - 1))
    w = (t - times[k]) / (times[k + 1] - times[k])
    return values[k] + w * (values[k + 1] - values[k])


def _dz_series(sample_times, grid_times, grid_z):
    """Attachment vertical displacement relative to the acquired zero (observed sample 0)."""
    z = [_interp(grid_times, grid_z, float(t)) for t in sample_times]
    return [v - z[0] for v in z]


def _point_z(origin, rotation, local, anchor_z):
    """World z of origin + R @ local minus the anchor z (cable_observation.py:27-35 and :38-48)."""
    rz = sum(float(rotation[2][c]) * float(local[c]) for c in range(3))
    return float(origin[2]) + rz - float(anchor_z)


def _planar(kind, files, source_manifest):
    ref = _decode_reference(files["truth-reference"])
    # Binding to the public SOURCE manifest (paired_export.py:322-323 writes source_manifest_sha256).
    if "source_manifest_sha256" not in ref:
        raise NormalizationRefused("planar reference lacks source_manifest_sha256")
    if source_manifest is None or _sha(source_manifest) != ref["source_manifest_sha256"]:
        raise NormalizationRefused("SOURCE manifest digest differs from the planar reference binding")
    for key in ("clocks", "physics_times_s", "lpt_true_sample_times_s", "force_true_sample_times_s"):
        if key not in ref:
            raise NormalizationRefused(f"planar reference lacks {key} (paired_export.py:318-325)")
    physics = [float(t) for t in ref["physics_times_s"]]
    out = {
        "clocks": {"force": _clock(ref["clocks"]["force"]), "lpt": _clock(ref["clocks"]["lpt"])},
        "lpt_true_times_s": [float(t) for t in ref["lpt_true_sample_times_s"]],
        "force_true_times_s": [float(t) for t in ref["force_true_sample_times_s"]],
        "release_time_s": None,
        "event_reference": None,
        "force_model": {"status": MODEL_MISMATCH,
                        "reason": "no noiseless filtered model is written to the planar reference (paired_export.py:318-325)"},
        "cable_dz_true_m": None,
    }
    if kind == "PLANAR_CONSTRAINED_GUIDE" or kind == "PLANAR_CONSTRAINED_GUIDE_JITTER":
        out["guide_displacement_m"] = [float(v) for v in ref["attachment_vertical_m"]]
        out["event_reference"] = {k: float(ref["events"][k]) for k in
                                  ("mathematical_motion_start_s", "bottom_s", "motion_end_s")}
    else:
        if kind == "PLANAR_CABLE_TAUT":
            if "attachment_vertical_m" not in ref:
                raise NormalizationRefused("cable reference lacks attachment_vertical_m (paired_export.py:162)")
            out["cable_dz_true_m"] = _dz_series(out["lpt_true_times_s"], physics,
                                                [float(v) for v in ref["attachment_vertical_m"]])
    return out


def _latent_loads(frames, routing):
    """Latent per-plate loads exactly as the producer forms them (export_spatial_hold_observations.py:46,49-52).

    edges are the frame times; loads[i] = [-force_on_plate_world_n[side][2] for side in (left, right)] for routing[i],
    where routing[i] is the route_contacts output for frame i (frames[:-1]).
    """
    if len(routing) != len(frames) - 1:
        raise NormalizationRefused("routing must cover frames[:-1] (export_spatial_hold_observations.py:49)")
    edges = [float(f["t"]) for f in frames]
    loads = [[-float(r["force_on_plate_world_n"][side][2]) for side in ("left", "right")] for r in routing]
    return {"edges_s": edges, "loads_n": loads}


def _spatial(kind, files, source_manifest):
    ref = _decode_reference(files["truth-reference"])
    for key in ("source_manifest_sha256", "frames", "lpt_true_times_s", "force_true_times_s",
                "force_clock", "lpt_clock", "controls"):
        if key not in ref:
            raise NormalizationRefused(f"spatial reference lacks {key} (export_spatial_hold_observations.py:116-120)")
    if source_manifest is None:
        raise NormalizationRefused("spatial normalization needs the bound SOURCE manifest")
    if _sha(source_manifest) != ref["source_manifest_sha256"]:
        raise NormalizationRefused("SOURCE manifest digest differs from the reference binding")
    lpt = json.loads(source_manifest.decode("utf-8"))["lpt"]
    local, anchor = lpt["attachment_local_m"], lpt["anchor_world_m"]
    frames = ref["frames"]
    grid = [float(f["t"]) for f in frames]
    grid_z = [_point_z(f["bar_frame"]["position"], f["bar_frame"]["rotation"], local, anchor[2]) for f in frames]
    lpt_times = [float(t) for t in ref["lpt_true_times_s"]]
    out = {
        "clocks": {"force": _clock(ref["force_clock"]), "lpt": _clock(ref["lpt_clock"])},
        "lpt_true_times_s": lpt_times,
        "force_true_times_s": [float(t) for t in ref["force_true_times_s"]],
        "release_time_s": None if ref["controls"].get("release_at_s") is None else float(ref["controls"]["release_at_s"]),
        "event_reference": None,
        "force_model": {"status": COMPARABLE, "name": "MODEL_REFERENCE_NOISELESS_V1",
                        "reason": "noiseless producer model is built in Phase B from the protected latent loads (model_reference.py)"},
        "cable_dz_true_m": _dz_series(lpt_times, grid, grid_z),
        "latent": _latent_loads(frames, ref["routing"]),
    }
    if kind == "SPATIAL_RELEASE" and out["release_time_s"] is None:
        raise NormalizationRefused("release case without controls.release_at_s")
    return out


def normalize_reference(kind, files, source_manifest=None, *, case_id=None):
    """Normalize the verified truth-reference roles of one package.

    files: {role: {"name", "bytes", "sha256", "media_type"}} as returned by load_protected_reference.
    source_manifest: the SOURCE/manifest.json bytes for the package (spatial cable geometry; digest-bound).
    Returns the NormalizedReference dict. Any layout mismatch raises NormalizationRefused.
    """
    if kind not in ROLES_BY_KIND:
        raise NormalizationRefused(f"unknown package kind {kind}")
    missing = [r for r in ROLES_BY_KIND[kind] if r not in files]
    if missing:
        raise NormalizationRefused(f"missing roles {missing}")
    if case_id is None:
        raise NormalizationRefused("case_id is required: catalog paths must bind to the case")
    checks = _check_checksums(files, case_id)
    body = _spatial(kind, files, source_manifest) if kind in SPATIAL_KINDS else _planar(kind, files, source_manifest)
    return {"kind": "RES908NormalizedReference", "normalizer": {"id": NORMALIZER_ID, "version": NORMALIZER_VERSION},
            "package_kind": kind, "checksum_check": checks, "comparability": dict(COMPARABILITY[kind]),
            **body}
