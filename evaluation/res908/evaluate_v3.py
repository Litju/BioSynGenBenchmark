"""RES-908 amendment 3 rows (additive). Every v2 function is reused unchanged; this module only adds rows.

Rows: GUIDED_EVENTS_A, EVENT_BRACKET_B (guide, jitter); FORCE_STATS_B_MODEL_PLANAR and PLANAR_REFERENCE_RESIDUAL_B
(four planar cases); PRE_RELEASE_WINDOW_A, PRE_RELEASE_DESCRIPTOR_IDENTITY_A and FORCE_STATS_B_PRE_RELEASE (release).
Admission uses per-case pins. Values derived from protected references appear only in protected outcomes.
"""

import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist

from . import evaluate as E
from . import evaluate_v2 as E2
from . import model_reference_planar as MP
from . import references as R
from . import references_v2 as V
from . import references_v3 as R3

HERE = Path(__file__).resolve().parent
SPEC_V3_PATH = HERE / "spec-v3-amendment.json"
HASH_V3_PATH = HERE / "spec-v3-amendment.sha256"
PINS_V3_PATH = HERE / "cohort-pins-v3.json"
PINS_V3_SHA_PATH = HERE / "cohort-pins-v3.sha256"
SCHEMA_V3 = "RES908-EVALUATION-AMENDMENT-3.0"
ALPHA = 1e-3
M_FORCE = 45
M_RESIDUAL = 24
U = 2.0 ** -53
EVENT_KEYS = {"GUIDED_VERTICAL_MOVEMENT_ONSET_V1": "mathematical_motion_start_s",
              "GUIDED_VERTICAL_COORDINATE_REVERSAL_V1": "bottom_s",
              "GUIDED_VERTICAL_MOVEMENT_TERMINATION_V1": "motion_end_s"}
EVENT_ORDER = list(EVENT_KEYS)
PIN_FIELDS_V3 = ("consumer_attempt_id", "consumer_revision", "native_build", "image_id", "projection_id",
                 "projection_policy")


# ------------------------------------------------------------------ spec and pins

def load_spec_v3(path=SPEC_V3_PATH, hash_path=HASH_V3_PATH):
    data = Path(path).read_bytes()
    obj = json.loads(data.decode("utf-8"))
    if obj.get("schema") != SCHEMA_V3:
        raise E.SpecIntegrityError("not a RES908-EVALUATION-AMENDMENT-3.0 document")
    digest = hashlib.sha256(E.canonical_bytes({k: v for k, v in obj.items() if k != "spec_rules_sha256"})).hexdigest()
    if digest != obj.get("spec_rules_sha256"):
        raise E.SpecIntegrityError("amendment rules digest does not match its content")
    if Path(hash_path).read_text(encoding="ascii").split()[0] != digest:
        raise E.SpecIntegrityError("spec-v3-amendment.sha256 does not match")
    return obj, hashlib.sha256(data).hexdigest()


def load_pins_v3(spec, path=PINS_V3_PATH, sha_path=PINS_V3_SHA_PATH):
    data = Path(path).read_bytes()
    pins = json.loads(data.decode("utf-8"))
    if pins.get("kind") != "RES908CohortPinsV3" or pins.get("amendment_rules_sha256") != spec["spec_rules_sha256"]:
        raise E2.PinsRefused("v3 pins are not bound to the amendment rules")
    if Path(sha_path).read_text(encoding="ascii").split()[0] != hashlib.sha256(data).hexdigest():
        raise E2.PinsRefused("cohort-pins-v3.sha256 does not match")
    return pins


def admit_case_v3(case, pin, record, superseded):
    """The v2 per-case admission checks against per-case pins (no cohort-shared head)."""
    key, reasons = case["case_key"], []
    if record["attempt_id"] != pin["consumer_attempt_id"]:
        reasons.append(f"{key}: attempt id differs from the pin")
    if record["package_id"] != case["package_id"]:
        reasons.append(f"{key}: package id differs from the spec")
    if record["source_manifest_sha256"] != case["source_manifest"]["sha256"]:
        reasons.append(f"{key}: SOURCE manifest digest differs")
    for field in ("consumer_revision", "native_build"):
        if record[field] != pin[field]:
            reasons.append(f"{key}: {field} differs from the pin")
    iso = record.get("isolation")
    if iso is None or set(iso) != E2.ISOLATION_KEYS:
        reasons.append(f"{key}: isolation.json absent or incomplete")
    else:
        if iso["probe_passed"] is not True or any(iso[k] is None for k in E2.ISOLATION_KEYS):
            reasons.append(f"{key}: isolation probe or identity incomplete")
        if iso["native_extension_sha256"] != record["native_build"] or iso["image_id"] != pin["image_id"]:
            reasons.append(f"{key}: isolation native or image differs")
        if iso["projection_id"] != pin["projection_id"] or (
                E2.canonical_field(iso["projection_policy"]) != E2.canonical_field(pin["projection_policy"])):
            reasons.append(f"{key}: isolation projection differs from the pin")
    if record["attempt_id"] in superseded:
        reasons.append(f"{key}: attempt is superseded ({superseded[record['attempt_id']]['reason_code']})")
    return reasons


# ------------------------------------------------------------------ thresholds (T_B_FORCE_V3, T_B_RESIDUAL_V3)

def _z(m, n=1):
    return NormalDist().inv_cdf(1 - ALPHA / (2 * m * n))


def force_thresholds_v3(sigma, n, step, weights):
    w = [float(v) for v in weights]
    return {"mean": _z(M_FORCE) * sigma / math.sqrt(n) + step / 2,
            "peak": _z(M_FORCE, n) * sigma + step / 2,
            "integral": _z(M_FORCE) * sigma * math.sqrt(sum(v * v for v in w)) + step / 2 * sum(w)}


def force_stats_v3(consumer_stats, ref_force, native_times, sigma_n, step):
    """E2.force_stats_b semantics with the amendment family (M = 45)."""
    n = len(ref_force["left"])
    if n < 2:
        return {"status": "NOT_EMITTED", "reason": "fewer than two samples"}
    weights = V.trapezoid_weights(native_times)
    left, right = [float(x) for x in ref_force["left"]], [float(x) for x in ref_force["right"]]
    series = {"left": left, "right": right, "total": [a + b for a, b in zip(left, right)]}
    out = {}
    for name, values in series.items():
        if name == "total":
            sigma, step_eff = math.sqrt(float(sigma_n["left"]) ** 2 + float(sigma_n["right"]) ** 2), 2 * step
        else:
            sigma, step_eff = float(sigma_n[name]), step
        refs = {"mean": sum(values) / n, "peak": max(abs(v) for v in values), "integral": E2._trapz(native_times, values)}
        th = force_thresholds_v3(sigma, n, step_eff, weights)
        cons = (consumer_stats or {}).get(name, {})
        metrics = {}
        for metric in ("mean", "peak", "integral"):
            value = cons.get(metric)
            if value is None:
                metrics[metric] = dict(status="NOT_EMITTED", threshold=th[metric])
                continue
            diff = abs(float(value) - refs[metric])
            metrics[metric] = dict(status="PASS" if diff <= th[metric] else "FAIL", consumer=float(value),
                                   reference=refs[metric], abs_diff=diff, threshold=th[metric], statistical=True)
        out[name] = metrics
    return out


def _chi2_quantile(p, k):
    """Wilson-Hilferty chi-square quantile (declared approximation in T_B_RESIDUAL_V3)."""
    z = NormalDist().inv_cdf(p)
    return k * (1 - 2 / (9 * k) + z * math.sqrt(2 / (9 * k))) ** 3


def residual_rows(observed, model, sigma, step):
    """PLANAR_REFERENCE_RESIDUAL_B for one plate: mean, sd and max of observed - model."""
    r = [float(a) - float(b) for a, b in zip(observed, model)]
    n = len(r)
    mean = sum(r) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in r) / (n - 1))
    peak = max(abs(x) for x in r)
    lo = sigma * math.sqrt(_chi2_quantile(ALPHA / (2 * M_RESIDUAL), n - 1) / (n - 1)) - step / 2
    hi = sigma * math.sqrt(_chi2_quantile(1 - ALPHA / (2 * M_RESIDUAL), n - 1) / (n - 1)) + step / 2
    mean_th = _z(M_RESIDUAL) * sigma / math.sqrt(n) + step / 2
    max_th = _z(M_RESIDUAL, n) * sigma + step / 2
    return {"mean": dict(status="PASS" if abs(mean) <= mean_th else "FAIL", value=mean, threshold=mean_th),
            "sd": dict(status="PASS" if lo <= sd <= hi else "FAIL", value=sd, interval=[lo, hi]),
            "max": dict(status="PASS" if peak <= max_th else "FAIL", value=peak, threshold=max_th), "n": n}


# ------------------------------------------------------------------ planar FORCE rows

def planar_force_rows(case, adapter, loaded, manifest, streams):
    """FORCE_STATS_B_MODEL_PLANAR and PLANAR_REFERENCE_RESIDUAL_B. Values stay in the protected outcome."""
    reference = json.loads(loaded["files"]["truth-reference"]["bytes"].decode("utf-8"))
    support = loaded["files"]["truth-support-intervals"]["bytes"]
    force = streams["force"]
    step, saturation = __import__("evaluation.res908.truth_normalizer", fromlist=["x"]).adc_declaration(
        case["kind"], manifest)
    if set(saturation) & set(force["sample_index"]):
        return {"FORCE_STATS_B_MODEL_PLANAR": {"status": "NOT_EMITTED", "reason": "SATURATION_PRESENT"},
                "PLANAR_REFERENCE_RESIDUAL_B": {"status": "NOT_EMITTED", "reason": "SATURATION_PRESENT"}}
    try:
        built = MP.planar_reference(case["kind"], reference, support, manifest, force["sample_index"])
    except MP.ReferenceInsufficient as exc:
        return {"FORCE_STATS_B_MODEL_PLANAR": {"status": "REFERENCE_INSUFFICIENT", "reason": str(exc)},
                "PLANAR_REFERENCE_RESIDUAL_B": {"status": "REFERENCE_INSUFFICIENT", "reason": str(exc)}}
    sigma = {s: built["front_end"]["plates"][s]["noise_sd_n"] for s in ("left", "right")}
    stats = force_stats_v3(adapter.force_statistics(case["case_key"]), built["model"], force["time_s"], sigma, step)
    residual = {side: residual_rows(force[f"force_{side}_N"], built["model"][side], sigma[side], step)
                for side in ("left", "right")}
    identity = {"model": MP.NAME, "version": MP.VERSION, "frame_count": built["frame_count"],
                "impulse_count": built["impulse_count"], "routed_contacts": built["routed_contacts"]}
    return {"FORCE_STATS_B_MODEL_PLANAR": {"reference": identity, "result": stats},
            "PLANAR_REFERENCE_RESIDUAL_B": {"reference": identity, "result": {
                side: {k: v for k, v in rows.items() if k != "n"} for side, rows in residual.items()}}}


# ------------------------------------------------------------------ guided events

def guided_events_payload(adapter, case_key):
    b = adapter.bundle(case_key)
    if not b.has("guided_vertical_events.json"):
        raise E.NotEmitted("no guided vertical events artifact in the bundle")
    doc = b.read("guided_vertical_events.json")
    payload = doc.get("payload", doc)
    if payload.get("state") != "COMPUTED":
        raise E.NotEmitted(f"guided events not computed: {payload.get('code')}")
    return payload


def guided_events_a(case, adapter, streams, manifest):
    key = case["case_key"]
    try:
        payload = guided_events_payload(adapter, key)
    except E.NotEmitted as exc:
        return E2._row("GUIDED_EVENTS_A", "NOT_EMITTED", reason=str(exc))
    notes = json.loads(manifest["operator_notes"])
    lpt = streams["lpt"]
    reference = R3.guided_events_reference(lpt["sample_index"], lpt["time_s"], lpt["displacement_m"],
                                           float(notes["lpt_encoder_resolution_m"]),
                                           float(manifest["lpt_stream"]["timebase"]["nominal_sampling_rate_hz"]))
    if reference.get("state") != "COMPUTED":
        return E2._row("GUIDED_EVENTS_A", "FAIL", reason=f"reference refused {reference.get('code')}")
    cmp = R3.compare_guided_events(payload, reference)
    return E2._row("GUIDED_EVENTS_A", cmp["status"], mismatches=cmp["mismatches"], tolerance="T_A_EVENT_IDENTITY")


def event_bracket_b(case, adapter, ref_doc):
    """EVENT_BRACKET_B: sample identities -> protected true LPT instants; exact containment and causal checks."""
    try:
        payload = guided_events_payload(adapter, case["case_key"])
    except E.NotEmitted as exc:
        return {"status": "NOT_EMITTED", "reason": str(exc)}
    true_t = [float(t) for t in ref_doc["lpt_true_sample_times_s"]]
    events = {k: float(ref_doc["events"][v]) for k, v in EVENT_KEYS.items()}
    checks, report = {}, {}
    checks["EVENT_INSTANTS_MONOTONE"] = all(b > a for a, b in zip(true_t, true_t[1:]))
    got = [e.get("event_definition_id") for e in payload.get("events", [])]
    checks["EVENT_UNIQUE"] = got == EVENT_ORDER
    if not checks["EVENT_UNIQUE"]:
        return {"status": "FAIL", "checks": checks, "emitted_definitions": got}
    onset_ref, bottom_ref, end_ref = (events[k] for k in EVENT_ORDER)
    windows = {EVENT_ORDER[0]: (onset_ref, bottom_ref), EVENT_ORDER[1]: (bottom_ref, end_ref),
               EVENT_ORDER[2]: (bottom_ref, math.inf)}
    for ev in payload["events"]:
        name = ev["event_definition_id"]
        b = ev["mathematical_event_bracket"]
        lo_k, hi_k, decl_k = b["lower"]["sample_index"], b["upper"]["sample_index"], ev["declaration"]["sample_index"]
        t_lo, t_hi, t_decl, t_ref = true_t[lo_k], true_t[hi_k], true_t[decl_k], events[name]
        checks[f"EVENT_CONTAINMENT.{name}"] = t_lo <= t_ref <= t_hi
        w_lo, w_hi = windows[name]
        checks[f"EVENT_CAUSAL_DECLARATION.{name}"] = w_lo < t_decl < w_hi
        crossing = ev["observable_crossing"].get("at", ev["observable_crossing"].get("plateau_first"))
        if not isinstance(crossing, dict) or "sample_index" not in crossing:
            return {"status": "FAIL", "checks": checks, "reason": f"{name} carries no observable crossing"}
        report[name] = {"reference_s": t_ref, "bracket_true_s": [t_lo, t_hi], "bracket_width_samples": hi_k - lo_k,
                        "bracket_width_s": t_hi - t_lo, "declaration_latency_s": t_decl - t_ref,
                        "observable_crossing_lag_s": true_t[crossing["sample_index"]] - t_ref,
                        "bracket_midpoint_error_s": (t_lo + t_hi) / 2 - t_ref}
    report["rejected_candidate_count"] = len(payload.get("rejected_candidates", []))
    status = "PASS" if all(checks.values()) else "FAIL"
    return {"status": status, "checks": checks, "reported_not_verdict": report,
            "coordinate_conversion": "sample identity -> protected lpt_true_sample_times_s[k]"}


# ------------------------------------------------------------------ release window

def window_statistics(results):
    """Map window result hooks to {channel: {mean, peak, integral}} with the v2 adapter mapping."""
    out = {ch: {"mean": None, "peak": None, "integral": None} for ch in ("left", "right", "total")}
    plate = {"LEFT": "left", "RIGHT": "right", "BOTH": "total", "TOTAL": "total"}
    for hook in results:
        p = hook["payload"]
        ch, op, value = plate.get(p.get("plate")), p.get("operation"), p.get("value")
        if ch is None:
            continue
        if op == "SAMPLE_MEAN" and ch != "total":
            out[ch]["mean"] = value
        elif op == "BILATERAL_OBSERVED_SUM" and ch == "total":
            out[ch]["mean"] = value
        elif op == "OBSERVED_PEAK":
            out[ch]["peak"] = value
        elif op == "OBSERVATION_DOMAIN_INTEGRAL":
            out[ch]["integral"] = value
    return out


def pre_release_window_a(stats, force, positions):
    reference = R.force_statistics(force["time_s"], force["force_left_N"], force["force_right_N"], positions)
    detail, failed, absent = {}, False, False
    for channel, metrics in reference.items():
        for metric, tol_key in (("mean", "tol_mean"), ("peak", "tol_peak"), ("integral", "tol_integral")):
            value = stats.get(channel, {}).get(metric)
            if value is None:
                absent = True
                detail[f"{channel}.{metric}"] = {"status": "NOT_EMITTED"}
                continue
            ok, diff = R.within(value, metrics[metric], metrics[tol_key])
            failed |= not ok
            detail[f"{channel}.{metric}"] = {"ok": ok, "abs_diff": float(diff), "tolerance": float(metrics[tol_key])}
    return E2._row("PRE_RELEASE_WINDOW_A", "FAIL" if failed else ("NOT_EMITTED" if absent else "PASS"),
                   detail=detail)
