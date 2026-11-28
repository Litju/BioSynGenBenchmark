"""RES-624 versioned physical failure contracts and pure-stdlib comparison."""
from __future__ import annotations

import math

SIGNATURE_VERSION = "RES624_FAILURE_SIGNATURE_V2"
RELEASE = "finger_release_at_1s"
CAPACITY = "arm_capacity_half_threshold"
REQUIRED_EVENTS = {RELEASE: ("GRASP_SLIP", "CONTACT_LOST"), CAPACITY: ("ACTUATOR_INFEASIBLE", "CAPACITY")}
REQUIRED_ADVERSARIAL_CODES = {
    "declared_friction_violated": "OUTSIDE_FRICTION_CONE",
    "forged_pad_body_identity": "GRASP_BODY_GEOM_MISMATCH",
    "forged_pad_contact_point": "CONTACT_POINT_OFF_REGISTERED_INTERFACE",
}
IDENTITY_FIELDS = ("head", "mujoco", "scipy", "numpy", "evaluator", "model_parameter_set_sha256", "controller")
PREFIX_METRICS = ("duration_s", "support_ratio", "bar_displacement_m")


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def valid_time(value):
    return finite_number(value) and value >= 0


def case_signature_problems(name, sig):
    if not isinstance(sig, dict) or sig.get("version") != SIGNATURE_VERSION or sig.get("case") != name:
        return ["negative signature missing or has unknown version or case"]
    if name not in REQUIRED_EVENTS:
        return ["unknown physical negative case"]
    event = sig.get("first_event")
    if (not isinstance(event, dict) or (event.get("code"), event.get("reason")) != REQUIRED_EVENTS[name]
            or not valid_time(event.get("t_s"))):
        return ["required physical event missing or incompatible"]
    identity = sig.get("identity")
    if not isinstance(identity, dict) or any(not identity.get(k) for k in IDENTITY_FIELDS):
        return ["negative case source or model identity missing"]
    diagnostics = sig.get("diagnostics")
    if (not isinstance(diagnostics, dict) or not diagnostics.get("failures")
            or not isinstance(diagnostics.get("first_events"), list) or event not in diagnostics["first_events"]):
        return ["raw failure diagnostics missing"]
    prefix = sig.get("qualified_prefix")
    if not isinstance(prefix, dict) or not valid_time(prefix.get("duration_s")):
        return ["pre-failure state missing"]
    if name == CAPACITY:
        static = sig.get("static_proof")
        if (not isinstance(static, dict) or type(static.get("bounded_status")) is not int
                or static["bounded_status"] != 2 or type(static.get("unbounded_status")) is not int
                or static["unbounded_status"] != 0 or static.get("code") != "ACTUATOR_INFEASIBLE"
                or not all(valid_time(static.get(k)) for k in ("max_generalized_residual", "residual_tolerance"))
                or not 0 <= static["max_generalized_residual"] <= static["residual_tolerance"]
                or not finite_number(static.get("max_utilization")) or static["max_utilization"] <= 1):
            return ["bounded-infeasible and unbounded-feasible static actuator proof missing"]
        saturation = sig.get("arm_saturation_s")
        witness = sig.get("arm_saturation")
        if (not valid_time(saturation) or saturation > event["t_s"]
                or not isinstance(witness, dict) or witness.get("t_s") != saturation
                or not isinstance(witness.get("actuator"), str) or not witness["actuator"]
                or not finite_number(witness.get("force")) or not valid_time(witness.get("capacity"))
                or witness["capacity"] <= 0 or abs(witness["force"]) < witness["capacity"]*(1-1e-9)
                or prefix != {"duration_s": 0.0, "outcome": "STATIC_ACTUATOR_INFEASIBLE"}):
            return ["initial static refusal or arm saturation missing"]
        return []
    transition = sig.get("commanded_transition_s")
    loss = sig.get("contact_loss_s")
    if (not valid_time(transition) or not valid_time(loss) or not transition <= event["t_s"] <= loss):
        return ["contact loss missing or inconsistent with the release command"]
    if (prefix.get("outcome") != "RECEIVING_HOLD_QUALIFIED"
            or any(not valid_time(prefix.get(k)) for k in PREFIX_METRICS)
            or not 0 < prefix["duration_s"] < transition):
        return ["pre-release hold did not qualify"]
    for key in ("support_share", "active_frame_fraction", "relative_tilt_deg"):
        values = prefix.get(key)
        if not isinstance(values, dict) or values.keys() != {"l", "r"} or not all(valid_time(n) for n in values.values()):
            return [f"pre-release {key} missing or malformed"]
    return []


def compare_case_signatures(a, b, *, onset_tolerance_s=.02, support_tolerance=.01, displacement_tolerance_m=1e-3):
    """Compare the preregistered physical mechanism and its required observations."""
    tolerances = (onset_tolerance_s, support_tolerance, displacement_tolerance_m)
    if any(not finite_number(t) or t <= 0 for t in tolerances):
        return ["invalid negative-signature tolerance"]
    if not isinstance(a, dict) or not isinstance(b, dict):
        return ["negative failure signature missing"]
    name = a.get("case")
    problems = case_signature_problems(name, a) + case_signature_problems(name, b)
    if problems:
        return problems
    for key in IDENTITY_FIELDS:
        if a["identity"][key] != b["identity"][key]:
            problems.append(f"negative-case identity {key} differs")

    def compare_measurement(label, va, vb, tolerance):
        if abs(va-vb) > tolerance:
            problems.append(f"{label} differs by {abs(va-vb):.4g} > {tolerance}")

    compare_measurement("required event time", a["first_event"]["t_s"], b["first_event"]["t_s"], onset_tolerance_s)
    if name == CAPACITY:
        compare_measurement("arm saturation time", a["arm_saturation_s"], b["arm_saturation_s"], onset_tolerance_s)
        return problems
    if a["commanded_transition_s"] != b["commanded_transition_s"]:
        problems.append("release command time differs")
    compare_measurement("contact loss time", a["contact_loss_s"], b["contact_loss_s"], onset_tolerance_s)
    pa, pb = a["qualified_prefix"], b["qualified_prefix"]
    for key, tol in zip(PREFIX_METRICS, tolerances):
        compare_measurement(f"pre-release {key}", pa[key], pb[key], tol)
    for key in ("support_share", "active_frame_fraction"):
        for side in ("l", "r"):
            compare_measurement(f"pre-release {key}.{side}", pa[key][side], pb[key][side], support_tolerance)
    return problems


def adversarial_key(name, sig):
    if (not isinstance(sig, dict) or sig.get("version") != SIGNATURE_VERSION or sig.get("challenge") != name
            or not isinstance(sig.get("expected"), str) or not sig["expected"]
            or sig.get("observed") != sig["expected"]):
        return None
    codes = sig.get("reason_codes")
    if not isinstance(codes, list) or not codes or any(not isinstance(code, str) or not code for code in codes):
        return None
    required = REQUIRED_ADVERSARIAL_CODES.get(name)
    if required is not None:
        return (sig["expected"], required) if required in codes else None
    return sig["expected"], tuple(sorted(set(codes)))
