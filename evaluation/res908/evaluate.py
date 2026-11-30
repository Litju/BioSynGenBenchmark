"""RES-908 evaluator skeleton.

Phase A (observation domain, comparison class A): consumer output against independent
references computed from authorized SOURCE observations and device-native capture edges.
Never reads protected reference values or TRUTH.

Phase B (manufactured reference conformance, comparison class B): consumer output against
protected TRUTH. Refused unless environment RES908_PROTECTED_PHASE=1 AND the caller's expected
spec hash equals the spec's in-file spec_sha256 AND spec-v1.sha256 matches.

Class C (empirical validation) is NOT_PERFORMED and has no entry point.

The consumer result format is not fixed yet. ConsumerResultAdapter defines the interface;
every method raises NotImplementedError, so unimplemented quantities report NOT_IMPLEMENTED.
"""

import csv
import hashlib
from fractions import Fraction as F
import io
import json
import os
from pathlib import Path

from . import references as R

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "spec-v1.json"
HASH_PATH = HERE / "spec-v1.sha256"
PHASE_ENV = "RES908_PROTECTED_PHASE"

REFUSAL_JITTER = "UNBOUNDED_SAMPLE_JITTER_DECLARED"
REFUSAL_SLACK = "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"
PROJECTION_GEOMETRY_CODES = frozenset({REFUSAL_SLACK, "LPT_CABLE_GEOMETRY_UNSUPPORTED"})
CAPTURE_CONTRACT = "BSMB-FOUR-EDGE-CAPTURE-1.0"
CAPTURE_MECHANISM = "SIMULATED_EXTERNAL_HARDWARE_CAPTURE"

# Phase-A allowlist for the capture authority file. reference_* keys are protected and never returned.
CAPTURE_TOP_KEYS = ("capture_error_bound_s", "contract_id", "mechanism", "capture_accuracy_status",
                    "fit_edge_indices", "held_out_edge_indices")
CAPTURE_DEVICE_KEYS = ("force", "lpt")


class SpecIntegrityError(RuntimeError):
    """The spec file does not match its canonical hash, the committed hash file, or a SOURCE digest."""


class ProtectedPhaseRefused(PermissionError):
    """The B phase was requested without the flag or with a mismatched spec hash."""


class ConsumerRevisionMixed(RuntimeError):
    """Final attempts do not share one integrated consumer head and native build."""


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
    """Read a SOURCE or DIAGNOSTICS artifact pinned by the spec, verifying digest and byte length."""
    try:
        data = source_object_path(lake_root, entry["sha256"]).read_bytes()
    except FileNotFoundError as exc:
        raise SpecIntegrityError(f"SOURCE object missing: {entry['path']}") from exc
    if hashlib.sha256(data).hexdigest() != entry["sha256"] or len(data) != entry["bytes"]:
        raise SpecIntegrityError(f"SOURCE object mismatch: {entry['path']}")
    return data


def load_source_csv(lake_root, entry):
    rows = list(csv.DictReader(io.StringIO(load_source_bytes(lake_root, entry).decode("utf-8"), newline="")))
    columns = {name: [row[name] for row in rows] for name in rows[0]}
    parsed = {}
    for name, values in columns.items():
        if name == "sample_index":
            parsed[name] = [int(v) for v in values]
        elif name == "slack":
            parsed[name] = [v == "1" for v in values]
        else:
            parsed[name] = [float(v) for v in values]
    return parsed


def load_source_manifest(lake_root, entry):
    return json.loads(load_source_bytes(lake_root, entry).decode("utf-8"))


def extract_capture_device_view(raw):
    """Key-allowlist view of a capture authority file (bytes). Returns only allowlisted keys.

    The parsed document is discarded after extraction. Nothing named reference_* is returned.
    """
    doc = json.loads(raw.decode("utf-8"))
    view = {key: doc[key] for key in CAPTURE_TOP_KEYS if key in doc}
    devices = doc.get("devices", {})
    view["devices"] = {name: {"edge_native_times_s": list(devices[name]["edge_native_times_s"])}
                       for name in CAPTURE_DEVICE_KEYS if name in devices}
    return view


def load_capture_device_view(lake_root, entry):
    """Phase-A loader for DIAGNOSTICS/capture_authority.json via the pinned digest and the allowlist."""
    return extract_capture_device_view(load_source_bytes(lake_root, entry))


def _cable_parameters(manifest):
    """Encoder quantum and angle uncertainty declared by the SOURCE manifest (never protected)."""
    if "lpt" in manifest and "encoder_resolution_m" in manifest["lpt"]:
        lpt = manifest["lpt"]
        model = lpt["inclination_model"]
        return lpt["encoder_resolution_m"], model["error_bound_rad"] + model["resolution_rad"] / 2
    derived = manifest["derived_observation"]
    model = derived["angle_model"]
    return derived["length_resolution_m"], model["error_bound_rad"] + model["resolution_rad"] / 2


def classify_projection(refusal_code, slack_count):
    """Lead rule: a refusal is CORRECT_REFUSAL only for a geometry/slack code AND observed slack samples."""
    if refusal_code in PROJECTION_GEOMETRY_CODES and slack_count > 0:
        return "CORRECT_REFUSAL"
    return "FAIL"


def check_single_head(records, package_ids):
    """Consumer binding. records: one dict per final attempt with package_id, consumer_revision, native_build, attempt_id.

    Returns SINGLE_INTEGRATED_HEAD with the shared revision, or raises ConsumerRevisionMixed.
    All package ids must be present exactly once and no old attempt may be mixed in.
    """
    by_package = {}
    for record in records:
        if record["package_id"] in by_package:
            raise ConsumerRevisionMixed("duplicate final attempt for a package")
        by_package[record["package_id"]] = record
    if set(by_package) != set(package_ids):
        raise ConsumerRevisionMixed("final attempts do not cover exactly the 8 packages")
    revisions = {r["consumer_revision"] for r in by_package.values()}
    builds = {r["native_build"] for r in by_package.values()}
    if len(revisions) != 1 or len(builds) != 1:
        raise ConsumerRevisionMixed("mixed consumer revisions or native builds")
    return {"status": "SINGLE_INTEGRATED_HEAD", "consumer_revision": revisions.pop(), "native_build": builds.pop()}


class ConsumerResultAdapter:
    """Interface to consumer result bundles. Method bodies raise NotImplementedError until the format is fixed.

    Sample lists are aligned to SOURCE sample order and must have the SOURCE length.
    cable_* methods return either the list or {"refusal": code} for a typed refusal.
    """

    def final_attempt_records(self):
        """Return one dict per final attempt: package_id, consumer_revision, native_build, attempt_id."""
        raise NotImplementedError("consumer result format not fixed")

    def force_samples(self, case_key):
        """Return {'force_left_N': [...], 'force_right_N': [...]} as emitted sample values."""
        raise NotImplementedError("consumer result format not fixed")

    def lpt_samples(self, case_key):
        """Return {'displacement_m': [...]} as emitted sample values."""
        raise NotImplementedError("consumer result format not fixed")

    def force_statistics(self, case_key):
        """Return {'left'|'right'|'total': {'mean','peak','integral'}} on the full window, native timebase."""
        raise NotImplementedError("consumer result format not fixed")

    def clock_identification(self, case_key):
        """Return the relative-map receipt: status, polygon_vertices and beta_interval as 'num/den' string pairs, and B_total_s (binary64)."""
        raise NotImplementedError("consumer result format not fixed")

    def cable_nominal(self, case_key):
        """Return the list of nominal vertical displacements dz_i (m) for the full window, or {'refusal': code}."""
        raise NotImplementedError("consumer result format not fixed")

    def cable_intervals(self, case_key):
        """Return the list of (lower_m, upper_m) for the full window, or {'refusal': code}."""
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
    reference = R.force_statistics(source["time_s"], source["force_left_N"], source["force_right_N"], window)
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


def _compare_clock(case_key, adapter, view, expect_no_map):
    """A-phase clock: independent LPT-native -> FORCE-native relative map from device-native edges only.

    Exact comparison where both sides are rational: polygon vertices and the beta interval (num/den
    strings from the consumer receipt). B_total is a binary64 field and is compared with the 16u slack.
    The relative map is not physical time and no physical-time claim is made here.
    """
    try:
        got = adapter.clock_identification(case_key)
    except NotImplementedError:
        return _row("CLOCK_IDENT_A", "NOT_IMPLEMENTED")
    if view.get("contract_id") != CAPTURE_CONTRACT or view.get("mechanism") != CAPTURE_MECHANISM:
        return _row("CLOCK_IDENT_A", "FAIL", reason="capture contract or mechanism mismatch")
    if list(view["fit_edge_indices"]) != list(R.FIT_EDGES) or list(view["held_out_edge_indices"]) != list(R.HELD_OUT_EDGES):
        return _row("CLOCK_IDENT_A", "FAIL", reason="edge index convention mismatch")
    lpt_x = view["devices"]["lpt"]["edge_native_times_s"]
    force_y = view["devices"]["force"]["edge_native_times_s"]
    ident = R.affine_identification(lpt_x, force_y, view["capture_error_bound_s"])
    if expect_no_map:
        status = "PASS" if got.get("status") != "ADMITTED" else "FAIL"
        return _row("CLOCK_IDENT_A", status, independent=ident["status"], reason="coupled map must not be emitted")
    if ident["status"] != "ADMITTED":
        status = "PASS" if got.get("status") != "ADMITTED" else "FAIL"
        return _row("CLOCK_IDENT_A", status, independent=ident["status"])
    if got.get("status") != "ADMITTED":
        return _row("CLOCK_IDENT_A", "FAIL", independent="ADMITTED", consumer=got.get("status"))
    # Exact: polygon vertices and beta interval.
    consumer_vertices = {(R.parse_rational(a), R.parse_rational(b)) for a, b in got["polygon_vertices"]}
    own_vertices = set(ident["vertices"])
    own_betas = [b for _, b in ident["vertices"]]
    consumer_beta = tuple(R.parse_rational(v) for v in got["beta_interval"])
    polygon_exact = consumer_vertices == own_vertices
    beta_exact = consumer_beta == (min(own_betas), max(own_betas))
    # binary64 field: B_total, slack 16u on the envelope comparison only.
    slack = 16 * R.U * max(F(1), max(abs(F(v)) for v in lpt_x + force_y))
    envelope = max(R.clock_envelope(ident, F(x)) for x in (min(lpt_x), max(lpt_x)))
    b_total = F(got["B_total_s"])
    envelope_ok = b_total + slack >= envelope
    ok = polygon_exact and beta_exact and envelope_ok
    return _row("CLOCK_IDENT_A", "PASS" if ok else "FAIL", independent="ADMITTED",
                polygon_exact=polygon_exact, beta_interval_exact=beta_exact, envelope_ok=envelope_ok)


def _cable_rows(case_key, adapter, manifest, angle, whole_record_refusal):
    slack_count = sum(angle["slack"])
    readings, thetas = angle["encoder_length_m"], angle["inclination_rad"]
    if whole_record_refusal:
        try:
            result = adapter.cable_intervals(case_key)
        except NotImplementedError:
            return [_row("CABLE_PROJECTION_WHOLE_RECORD", "NOT_IMPLEMENTED")]
        if isinstance(result, dict) and "refusal" in result:
            ok = result["refusal"] == REFUSAL_SLACK and slack_count > 0
            return [_row("CABLE_PROJECTION_WHOLE_RECORD", "CORRECT_REFUSAL" if ok else "FAIL",
                         code=result["refusal"], slack_count=slack_count)]
        return [_row("CABLE_PROJECTION_WHOLE_RECORD", "FAIL", reason="no whole-record refusal emitted",
                     slack_count=slack_count)]
    if slack_count:
        return [_row("CABLE_DZ_NOMINAL_A", "FAIL", reason="slack samples present in supported projection record",
                     slack_count=slack_count),
                _row("CABLE_INTERVAL_SOUND_A", "FAIL", reason="slack samples present", slack_count=slack_count)]
    quantum, theta_err = _cable_parameters(manifest)
    try:
        nominal = adapter.cable_nominal(case_key)
        intervals = adapter.cable_intervals(case_key)
    except NotImplementedError:
        return [_row("CABLE_DZ_NOMINAL_A", "NOT_IMPLEMENTED"), _row("CABLE_INTERVAL_SOUND_A", "NOT_IMPLEMENTED")]
    refused = [r for r in (nominal, intervals) if isinstance(r, dict) and "refusal" in r]
    if refused:
        code = refused[0]["refusal"]
        status = classify_projection(code, slack_count)
        return [_row("CABLE_DZ_NOMINAL_A", status, code=code, slack_count=slack_count),
                _row("CABLE_INTERVAL_SOUND_A", status, code=code, slack_count=slack_count)]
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


def _guide_attachment(key, adapter, lpt):
    try:
        got = adapter.lpt_samples(key)["displacement_m"]
    except NotImplementedError:
        return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "NOT_IMPLEMENTED")
    d = lpt["displacement_m"]
    ok = all(abs(float(got[i]) - (d[i] - d[0])) <= R.guide_attachment_tolerance(d[i], d[0]) for i in range(len(d)))
    return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "PASS" if ok else "FAIL")


def run_observation_domain(spec, lake_root, adapter):
    """Phase A. Returns per-case quantity rows, or a refusal if the consumer revision is mixed.

    Protected reference values are never read. Pre-release release-window quantities are
    BLOCKED_PROTECTED_WINDOW because the window boundary needs the protected clock map.
    """
    try:
        records = adapter.final_attempt_records()
        binding = check_single_head(records, [c["package_id"] for c in spec["cases"]])
    except NotImplementedError:
        binding = {"status": "NOT_IMPLEMENTED"}
    except ConsumerRevisionMixed as exc:
        return {"phase": "A_OBSERVATION_DOMAIN", "spec_sha256": spec["spec_sha256"],
                "binding": {"status": "REFUSED_MIXED_CONSUMER_REVISION", "reason": str(exc)}, "cases": {}}
    out = {}
    for case in spec["cases"]:
        key, kind = case["case_key"], case["kind"]
        rows = []
        streams = {name: load_source_csv(lake_root, entry) for name, entry in case["source_streams"].items()
                   if name in ("force", "lpt", "angle")}
        view = load_capture_device_view(lake_root, case["capture_evidence"])
        rows.append(_compare_clock(key, adapter, view, expect_no_map=(kind == "PLANAR_CONSTRAINED_GUIDE_JITTER")))
        if "force" in streams:
            rows.append(_compare_force_samples(key, adapter, streams["force"]))
            if kind == "SPATIAL_RELEASE":
                rows.append(_row("FORCE_STATS_A", "BLOCKED_PROTECTED_WINDOW",
                                 reason="pre-release window boundary needs the protected clock map"))
            else:
                rows.append(_compare_force_stats(key, adapter, streams["force"]))
        if "lpt" in streams:
            rows.append(_compare_lpt_samples(key, adapter, streams["lpt"]))
        if kind == "PLANAR_CONSTRAINED_GUIDE":
            rows.append(_guide_attachment(key, adapter, streams["lpt"]))
        if kind == "SPATIAL_RELEASE":
            for name in ("CABLE_DZ_NOMINAL_A", "CABLE_INTERVAL_SOUND_A"):
                rows.append(_row(name, "BLOCKED_PROTECTED_WINDOW",
                                 reason="pre-release window boundary needs the protected clock map"))
        elif kind in ("PLANAR_CABLE_TAUT", "SPATIAL_HOLD"):
            manifest = load_source_manifest(lake_root, case["source_manifest"])
            rows.extend(_cable_rows(key, adapter, manifest, streams["angle"], whole_record_refusal=False))
        elif kind == "PLANAR_CABLE_SLACK":
            manifest = load_source_manifest(lake_root, case["source_manifest"])
            rows.extend(_cable_rows(key, adapter, manifest, streams["angle"], whole_record_refusal=True))
        out[key] = rows
    return {"phase": "A_OBSERVATION_DOMAIN", "spec_sha256": spec["spec_sha256"], "binding": binding, "cases": out}


def load_protected_reference(case_key, truth_root):
    """Read protected TRUTH for one case. Not implemented in the preparation phase.

    Artifact names and keys follow the producer writers (see spec protected_inputs). Notably the planar
    reference.json and spatial reference.json.gz; the device-edge reference (reference_edge_times_s) lives in
    the capture authority and is used only here, in B, for the true map check.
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
