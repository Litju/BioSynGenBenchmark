"""RES-624 versioned physical failure contracts and pure-stdlib comparison."""
from __future__ import annotations

import math

SIGNATURE_VERSION = "RES624_FAILURE_SIGNATURE_V2"
RELEASE = "finger_release_at_1s"
CAPACITY = "arm_capacity_half_threshold"
REQUIRED_EVENTS = {RELEASE: ("GRASP_SLIP", "CONTACT_LOST"), CAPACITY: ("ACTUATOR_INFEASIBLE", "CAPACITY")}
CAPACITY_SCALE = 0.0712890625
ARM_SUFFIXES = ("_sh_flex", "_sh_abd", "_sh_rot", "_elbow_flex", "_forearm_sup", "_wrist_flex", "_wrist_dev",
                "_girdle_elev", "_girdle_prot")
ADVERSARIAL_EXPECTATIONS = {
    "actuator_capacity_exceeded": ("ACTUATOR_INFEASIBLE", "CAPACITY"),
    "bar_axial_slip_5mm": ("GRASP_SLIP", "AXIAL_SLIP_EXCEEDS_GRIP"),
    "bar_tilt_10deg_zero_translation": ("NUMERICAL_NOT_QUALIFIED", "ANGULAR_ATTITUDE_REFERENCE_MISMATCH"),
    "declared_friction_violated": ("CONTACT_INADMISSIBLE", "OUTSIDE_FRICTION_CONE"),
    "external_support_hand_load_5pct": ("GRASP_UNSUPPORTED", "INSUFFICIENT_HAND_SUPPORT"),
    "forearm_relabelled_support": ("GRASP_UNSUPPORTED", "INSUFFICIENT_HAND_SUPPORT"),
    "forged_pad_body_identity": ("GRASP_IDENTITY_UNADMISSIBLE", "GRASP_BODY_GEOM_MISMATCH"),
    "forged_pad_contact_point": ("GRASP_IDENTITY_UNADMISSIBLE", "CONTACT_POINT_OFF_REGISTERED_INTERFACE"),
    "hand_contacts_deleted": ("NUMERICAL_NOT_QUALIFIED", "BAR_BALANCE_OPEN_UNDECLARED_LOAD"),
    "hand_frames_ramp_5deg": ("GRASP_SLIP", "RELATIVE_ROTATION_EXCEEDS_GRIP"),
    "incorrect_bar_inertia": ("NUMERICAL_NOT_QUALIFIED", "ANGULAR_MOMENTUM_REFERENCE_MISMATCH"),
    "misassigned_contact_moment": ("NUMERICAL_NOT_QUALIFIED", "ANGULAR_MOMENTUM_REFERENCE_MISMATCH"),
    "non_foot_floor_contact": ("RECEIVING_UNSTABLE", "NON_FOOT_FLOOR_CONTACT"),
    "reversed_hand_forces": ("NUMERICAL_NOT_QUALIFIED", "BAR_BALANCE_OPEN_UNDECLARED_LOAD"),
    "right_grip_zero_load_left_carries_all": ("GRASP_NOT_BILATERAL", "UNILATERAL_OR_NON_LOAD_BEARING_HAND"),
    "right_hand_frame_10deg_offset": ("GRASP_SLIP", "HAND_FRAME_GRIP_AXIS_MISALIGNED"),
    "segment_only_no_grasp_contact": ("GRASP_GEOMETRY_INFEASIBLE", "NO_PERMITTED_GRASP_CONTACT"),
    "static_not_certified": ("STATIC_NOT_CERTIFIED", "STATIC_GRASP_INFEASIBLE"),
    "thigh_relabelled_support": ("GRASP_UNSUPPORTED", "INSUFFICIENT_HAND_SUPPORT"),
    "torso_relabelled_support": ("GRASP_UNSUPPORTED", "INSUFFICIENT_HAND_SUPPORT"),
    "undeclared_bar_support": ("NUMERICAL_NOT_QUALIFIED", "BAR_BALANCE_OPEN_UNDECLARED_LOAD"),
    "unilateral_support_left_only": ("GRASP_NOT_BILATERAL", "UNILATERAL_OR_NON_LOAD_BEARING_HAND"),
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
    failures = diagnostics.get("failures") if isinstance(diagnostics, dict) else None
    events = diagnostics.get("first_events") if isinstance(diagnostics, dict) else None
    if (not isinstance(failures, list) or not isinstance(events, list)
            or not any(isinstance(f, dict) and (f.get("outcome"), f.get("reason")) == REQUIRED_EVENTS[name] for f in failures)
            or event not in events
            or any(not isinstance(e, dict) or not valid_time(e.get("t_s")) for e in events)):
        return ["raw failure diagnostics missing"]
    if any((e.get("code"), e.get("reason")) == REQUIRED_EVENTS[name] and e["t_s"] < event["t_s"] for e in events):
        return ["required event is not the first observed event of its kind"]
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
                or not isinstance(witness.get("actuator"), str) or not witness["actuator"].endswith(ARM_SUFFIXES)
                or not finite_number(witness.get("force")) or not valid_time(witness.get("capacity"))
                or witness["capacity"] <= 0 or abs(witness["force"]) < witness["capacity"]*(1-1e-9)
                or prefix != {"duration_s": 0.0, "outcome": "STATIC_ACTUATOR_INFEASIBLE"}):
            return ["initial static refusal or arm saturation missing"]
        return []
    transition = sig.get("commanded_transition_s")
    loss = sig.get("contact_loss_s")
    if (not valid_time(transition) or not valid_time(loss) or not transition <= event["t_s"] == loss):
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
        # The raw compiled digest is checked against each platform's own model receipt.
        if key != "model_parameter_set_sha256" and a["identity"][key] != b["identity"][key]:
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


def adversarial_key(name, sig, diagnostics):
    expected = ADVERSARIAL_EXPECTATIONS.get(name)
    if (not isinstance(sig, dict) or sig.get("version") != SIGNATURE_VERSION or sig.get("challenge") != name
            or expected is None or sig.get("expected") != expected[0] or sig.get("observed") != expected[0]):
        return None
    codes = sig.get("reason_codes")
    if (not isinstance(codes, list) or not codes
            or any(not isinstance(code, str) or not code for code in codes)
            or not isinstance(diagnostics, list) or not diagnostics or not isinstance(diagnostics[0], dict)
            or diagnostics[0].get("outcome") != expected[0] or diagnostics[0].get("reason_codes") != codes):
        return None
    if name == "hand_frames_ramp_5deg":
        witness = sig.get("rotation_witness")
        # A shorter observation window can surface axial slip before the same rotation limit is crossed.
        pose_codes = {"BAR_MOVED_IN_HAND", "AXIAL_SLIP_EXCEEDS_GRIP", expected[1]}
        if (set(codes) <= pose_codes and isinstance(witness, dict) and witness.get("side") == "r"
                and valid_time(witness.get("t_s"))
                and witness.get("limit") == 2.0 and finite_number(witness.get("value"))
                and witness["value"] > witness["limit"]):
            return expected
        return None
    return expected if expected[1] in codes else None
