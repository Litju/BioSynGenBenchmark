"""Derive RES-624 negative evidence from exported frames and independent assessments."""
from __future__ import annotations

from .grasp_contract import classify_frame
from .negative_signature import CAPACITY, REQUIRED_EVENTS, SIGNATURE_VERSION
from .receiving_acceptance import evaluate_receiving

SETTLE_S = .1


def _first_contact_loss(frames):
    for frame in frames:
        ledger = classify_frame(frame)
        if not any(row["active"] for row in ledger["contacts"]):
            return float(frame["t"])
    return None


def _first_arm_saturation(frames, arm_actuator_suffixes):
    for frame in frames:
        actuators = frame.get("actuators")
        if not actuators:
            continue
        for name, force, cap in zip(actuators["names"], actuators["force"], actuators["capacity"]):
            if name.endswith(arm_actuator_suffixes) and cap > 0 and abs(force) >= cap*(1-1e-9):
                return dict(t_s=float(frame["t"]), actuator=name, force=force, capacity=cap)
    return None


def _qualified_prefix(frames, dt_s, static_verdict, transition_s):
    end = transition_s-2.*dt_s
    prefix = [f for f in frames if f["t"] <= end]
    if end <= SETTLE_S+dt_s or len(prefix) < 2:
        return dict(duration_s=0.0, outcome=None)
    result = evaluate_receiving(prefix, dt_s, static_verdict)
    evidence = result.get("evidence", {})
    return dict(duration_s=float(prefix[-1]["t"]-prefix[0]["t"]), outcome=result["outcome"],
                support_ratio=evidence.get("hand_support_impulse_ratio"),
                support_share=evidence.get("hand_support_share"),
                bar_displacement_m=evidence.get("bar_displacement_in_hand_m"),
                relative_tilt_deg=(evidence.get("relative_bar_pose") or {}).get("max_tilt_deg"),
                active_frame_fraction=evidence.get("hand_active_frame_fraction"))


def case_failure_signature(name, frames, dt_s, static, result, receipt, *, transition_s=None, arm_actuator_suffixes=()):
    code, reason = REQUIRED_EVENTS[name]
    evidence = result.get("evidence", {})
    events = evidence.get("first_events", [])
    first = min((event for event in events if (event["code"], event["reason"]) == (code, reason)),
                key=lambda event: event["t_s"], default=None)
    signature = dict(version=SIGNATURE_VERSION, case=name, first_event=first,
                     diagnostics=dict(outcome=result.get("outcome"), reason=result.get("reason"),
                                      failures=result.get("failures"), first_events=events),
                     identity=dict(head=receipt["head"], mujoco=receipt["mujoco"], scipy=receipt["scipy"],
                                   numpy=receipt["numpy"], evaluator=receipt["evaluator"]["sha256"],
                                   model_parameter_set_sha256=receipt["models"][name]["parameter_set_sha256"],
                                   controller=receipt["controller"]["identity"]))
    if name == CAPACITY:
        saturation = _first_arm_saturation(frames, arm_actuator_suffixes)
        signature.update(static_proof=static["certificate"],
                         arm_saturation_s=saturation["t_s"] if saturation else None,
                         arm_saturation=saturation,
                         qualified_prefix=dict(duration_s=0.0, outcome="STATIC_" + static["verdict"]))
    else:
        signature.update(contact_loss_s=_first_contact_loss(frames), commanded_transition_s=transition_s,
                         qualified_prefix=_qualified_prefix(frames, dt_s, static["verdict"], transition_s))
    return signature
