"""RES-908 evaluator skeleton.

Phase A (observation domain, comparison class A): consumer output against independent
references computed from authorized SOURCE observations. Never reads TRUTH.

Phase B (manufactured reference conformance, comparison class B): consumer output against
protected TRUTH. Refused unless environment RES908_PROTECTED_PHASE=1 AND the spec's in-file
spec_sha256 equals the committed spec-v1.sha256 AND the caller passes the same expected hash.

Class C (empirical validation) is NOT_PERFORMED and has no entry point.

The consumer result format is not fixed yet. ConsumerResultAdapter defines the interface;
every method raises NotImplementedError, so unimplemented quantities report NOT_IMPLEMENTED.
"""

import csv
import hashlib
import io
import json
import os
from pathlib import Path

from . import references as R

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "spec-v1.json"
HASH_PATH = HERE / "spec-v1.sha256"
PHASE_ENV = "RES908_PROTECTED_PHASE"


class SpecIntegrityError(RuntimeError):
    """The spec file does not match its canonical hash or the committed hash file."""


class ProtectedPhaseRefused(PermissionError):
    """The B phase was requested without the flag or with a mismatched spec hash."""


def canonical_bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
            + "\n").encode("ascii")


def spec_digest(obj):
    return hashlib.sha256(canonical_bytes({k: v for k, v in obj.items() if k != "spec_sha256"})).hexdigest()


def load_spec(path=SPEC_PATH, hash_path=HASH_PATH):
    """Load the spec and verify its canonical hash against the in-file field and the committed hash file."""
    obj = json.loads(Path(path).read_bytes().decode("utf-8"))
    digest = spec_digest(obj)
    if digest != obj.get("spec_sha256"):
        raise SpecIntegrityError("spec_sha256 does not match canonical spec content")
    committed = Path(hash_path).read_text(encoding="ascii").split()[0]
    if committed != digest:
        raise SpecIntegrityError("spec-v1.sha256 does not match the spec")
    return obj


def source_object_path(lake_root, sha256):
    return Path(lake_root) / "source/objects/sha256" / sha256[:2] / sha256


def load_source_bytes(lake_root, entry):
    """Read a SOURCE artifact pinned by the spec, verifying its digest and byte length."""
    try:
        data = source_object_path(lake_root, entry["sha256"]).read_bytes()
    except FileNotFoundError as exc:
        raise SpecIntegrityError(f"SOURCE object missing: {entry['path']}") from exc
    if hashlib.sha256(data).hexdigest() != entry["sha256"] or len(data) != entry["bytes"]:
        raise SpecIntegrityError(f"SOURCE object mismatch: {entry['path']}")
    return data


def load_source_csv(lake_root, entry):
    rows = list(csv.DictReader(io.StringIO(load_source_bytes(lake_root, entry).decode("utf-8"), newline="")))
    columns = {}
    for name in rows[0]:
        columns[name] = [row[name] for row in rows]
    return {name: ([int(v) for v in values] if name == "sample_index" else
                   [v == "1" or v == "True" for v in values] if name == "slack" else
                   [float(v) for v in values]) for name, values in columns.items()}


def load_source_manifest(lake_root, entry):
    return json.loads(load_source_bytes(lake_root, entry).decode("utf-8"))


def _cable_parameters(manifest):
    """Encoder quantum and angle uncertainty declared by the SOURCE manifest (never truth)."""
    if "lpt" in manifest and "encoder_resolution_m" in manifest["lpt"]:
        lpt = manifest["lpt"]
        model = lpt["inclination_model"]
        return lpt["encoder_resolution_m"], model["error_bound_rad"] + model["resolution_rad"] / 2
    derived = manifest["derived_observation"]
    model = derived["angle_model"]
    return derived["length_resolution_m"], model["error_bound_rad"] + model["resolution_rad"] / 2


class ConsumerResultAdapter:
    """Interface to consumer result bundles. Method bodies are NotImplementedError until the format is fixed.

    Every sample list is aligned to SOURCE sample order and must have the SOURCE length.
    """

    def force_samples(self, case_key):
        """Return {'force_left_N': [...], 'force_right_N': [...]} as emitted sample values."""
        raise NotImplementedError("consumer result format not fixed")

    def lpt_samples(self, case_key):
        """Return {'displacement_m': [...]} as emitted sample values."""
        raise NotImplementedError("consumer result format not fixed")

    def force_statistics(self, case_key):
        """Return {'left'|'right'|'total': {'mean','peak','integral'}} on the full window, native timebase."""
        raise NotImplementedError("consumer result format not fixed")

    def cable_nominal(self, case_key):
        """Return the list of nominal vertical displacements dz_i (m) for the full window."""
        raise NotImplementedError("consumer result format not fixed")

    def cable_intervals(self, case_key):
        """Return the list of (lower_m, upper_m) for the full window."""
        raise NotImplementedError("consumer result format not fixed")

    def clock_identification(self, case_key):
        """Return {'alpha_s','beta','B_total_s', 'status'} or the refusal code, plus the window used."""
        raise NotImplementedError("consumer result format not fixed")

    def refusal_codes(self, case_key):
        """Return the list of typed refusal codes emitted for the case (empty if none)."""
        raise NotImplementedError("consumer result format not fixed")

    def event_brackets(self, case_key):
        """Return emitted candidate brackets, or None when no brackets are emitted (NOT_EMITTED)."""
        raise NotImplementedError("consumer result format not fixed")


def _row(name, status, **extra):
    return dict(quantity=name, status=status, **extra)


def _compare_force_samples(case_key, adapter, source):
    try:
        got = adapter.force_samples(case_key)
    except NotImplementedError:
        return _row("FORCE_SAMPLE_IDENTITY_A", "NOT_IMPLEMENTED")
    ok = all(len(got[k]) == len(source[k]) and all(float(a) == b for a, b in zip(got[k], source[k]))
             for k in ("force_left_N", "force_right_N"))
    return _row("FORCE_SAMPLE_IDENTITY_A", "PASS" if ok else "FAIL", tolerance="0 exact")


def _compare_lpt_samples(case_key, adapter, source):
    try:
        got = adapter.lpt_samples(case_key)
    except NotImplementedError:
        return _row("LPT_SAMPLE_IDENTITY_A", "NOT_IMPLEMENTED")
    ok = len(got["displacement_m"]) == len(source["displacement_m"]) and all(
        float(a) == b for a, b in zip(got["displacement_m"], source["displacement_m"]))
    return _row("LPT_SAMPLE_IDENTITY_A", "PASS" if ok else "FAIL", tolerance="0 exact")


def _compare_force_stats(case_key, adapter, source):
    window = range(len(source["force_left_N"]))
    times = source["time_s"]
    reference = R.force_statistics(times, source["force_left_N"], source["force_right_N"], window)
    try:
        got = adapter.force_statistics(case_key)
    except NotImplementedError:
        return _row("FORCE_STATS_A", "NOT_IMPLEMENTED")
    detail, failed = {}, False
    for channel, metrics in reference.items():
        for metric, tol_key in (("mean", "tol_mean"), ("peak", "tol_peak"), ("integral", "tol_integral")):
            ok, diff = R.within(got[channel][metric], metrics[metric], metrics[tol_key])
            failed |= not ok
            detail[f"{channel}.{metric}"] = dict(abs_diff=float(diff), tolerance=float(metrics[tol_key]), ok=ok)
    return _row("FORCE_STATS_A", "FAIL" if failed else "PASS", detail=detail)


def _compare_cable(case_key, adapter, manifest, angle):
    quantum, theta_err = _cable_parameters(manifest)
    readings, thetas = angle["encoder_length_m"], angle["inclination_rad"]
    if any(angle["slack"]):
        return [_row("CABLE_DZ_NOMINAL_A", "NOT_APPLICABLE_SLACK_SAMPLES"),
                _row("CABLE_INTERVAL_SOUND_A", "NOT_APPLICABLE_SLACK_SAMPLES")]
    try:
        nominal = adapter.cable_nominal(case_key)
        intervals = adapter.cable_intervals(case_key)
    except NotImplementedError:
        return [_row("CABLE_DZ_NOMINAL_A", "NOT_IMPLEMENTED"), _row("CABLE_INTERVAL_SOUND_A", "NOT_IMPLEMENTED")]
    nominal_ok, interval_ok = True, True
    for i in range(len(readings)):
        ref = R.cable_nominal_displacement(readings[i], thetas[i], readings[0], thetas[0])
        tol = R.cable_nominal_tolerance(readings[i], readings[0], ref)
        nominal_ok &= R.within(nominal[i], ref, tol)[0]
        ref_lo, ref_hi = R.cable_displacement_interval(readings[i], thetas[i], readings[0], thetas[0],
                                                       quantum, theta_err)
        tol_i = R.cable_interval_tolerance(readings[i], readings[0], ref_lo, ref_hi)
        lo, hi = intervals[i]
        interval_ok &= float(lo) <= ref_lo + tol_i and float(hi) >= ref_hi - tol_i
    return [_row("CABLE_DZ_NOMINAL_A", "PASS" if nominal_ok else "FAIL", n=len(readings)),
            _row("CABLE_INTERVAL_SOUND_A", "PASS" if interval_ok else "FAIL", n=len(readings))]


def run_observation_domain(spec, lake_root, adapter):
    """Phase A. Returns per-case quantity rows. Clock identification and release windows are blocked by D1."""
    out = {}
    for case in spec["cases"]:
        key, kind = case["case_key"], case["kind"]
        rows = []
        streams = {name: load_source_csv(lake_root, entry) for name, entry in case["source_streams"].items()
                   if name in ("force", "lpt", "angle")}
        if "force" in streams:
            rows.append(_compare_force_samples(key, adapter, streams["force"]))
            if kind == "SPATIAL_RELEASE":
                rows.append(_row("FORCE_STATS_A", "BLOCKED_OPEN_DECISION", reason="pre-release window needs clock map (D1)"))
            else:
                rows.append(_compare_force_stats(key, adapter, streams["force"]))
        if "lpt" in streams:
            rows.append(_compare_lpt_samples(key, adapter, streams["lpt"]))
        if kind in ("PLANAR_CABLE_TAUT", "SPATIAL_HOLD", "SPATIAL_RELEASE") and "angle" in streams:
            if kind == "SPATIAL_RELEASE":
                rows.append(_row("CABLE_DZ_NOMINAL_A", "BLOCKED_OPEN_DECISION",
                                 reason="pre-release window needs clock map (D1)"))
                rows.append(_row("CABLE_INTERVAL_SOUND_A", "BLOCKED_OPEN_DECISION",
                                 reason="pre-release window needs clock map (D1)"))
            else:
                manifest = load_source_manifest(lake_root, case["source_manifest"])
                rows.extend(_compare_cable(key, adapter, manifest, streams["angle"]))
        if kind == "PLANAR_CONSTRAINED_GUIDE":
            rows.append(_guide_attachment(key, adapter, streams["lpt"]))
        rows.append(_row("CLOCK_IDENT_A", "BLOCKED_OPEN_DECISION",
                         reason="reference_edge_times_s classification pending (D1); capture file not opened in prep"))
        out[key] = rows
    return {"phase": "A_OBSERVATION_DOMAIN", "spec_sha256": spec["spec_sha256"], "cases": out}


def _guide_attachment(key, adapter, lpt):
    try:
        got = adapter.lpt_samples(key)["displacement_m"]
    except NotImplementedError:
        return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "NOT_IMPLEMENTED")
    d = lpt["displacement_m"]
    ok = all(abs(float(got[i]) - (d[i] - d[0])) <= R.guide_attachment_tolerance(d[i], d[0]) for i in range(len(d)))
    return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "PASS" if ok else "FAIL")


def load_protected_reference(case_key, truth_root):
    """Read protected TRUTH for one case. Not implemented in prep.

    Artifacts (names learned from producer code, not opened):
      planar: TRUTH/<case>/reference.json with physics_times_s, attachment_vertical_m or bar_vertical_m,
              lpt_true_sample_times_s, force true sample times, clocks.{force,lpt}.{offset_s,drift_ppm},
              events.mathematical_motion_start_s, events.bottom_s, world_kind, source_manifest_sha256.
      spatial: TRUTH/<case>/reference.json.gz (+ checksums.sha256) with force_true_times_s,
               lpt_true_times_s, frames (t, contacts, bar_frame), controls.release_at_s,
               source_manifest_sha256.
    """
    raise NotImplementedError("protected reference loading is not implemented in the preparation phase")


def run_protected_conformance(spec, lake_root, truth_root, adapter, *, expected_sha256=None, environ=None):
    """Phase B entry point. Refuses unless the environment flag and the committed hash both check out.

    Raises ProtectedPhaseRefused when the flag is not "1", when the caller's expected_sha256 is absent or
    differs from the spec, or when the committed hash file differs from the spec's canonical hash.
    """
    environ = os.environ if environ is None else environ
    if environ.get(PHASE_ENV) != "1":
        raise ProtectedPhaseRefused(f"{PHASE_ENV} must be '1' for the protected phase")
    if expected_sha256 is None or expected_sha256 != spec.get("spec_sha256"):
        raise ProtectedPhaseRefused("expected spec sha256 does not match the spec")
    committed = Path(HASH_PATH).read_text(encoding="ascii").split()[0]
    if committed != spec["spec_sha256"]:
        raise ProtectedPhaseRefused("committed spec-v1.sha256 does not match the spec")
    for case in spec["cases"]:
        load_protected_reference(case["case_key"], truth_root)
    raise NotImplementedError("protected comparisons are implemented after the spec freeze")
