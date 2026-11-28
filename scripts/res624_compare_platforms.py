"""RES-624 Gate I: compare Windows and Linux qualification outputs.

    python -m scripts.res624_compare_platforms --root <dir with human-v2-receiving-*/> --out comparison.json

Bitwise equality is NOT required: the contact solver, BLAS and libm differ across platforms and a rigid-body
contact simulation amplifies last-bit differences. Qualification is a categorical decision, so the verdicts
(final verdict, per-case outcome and failure categories, adversarial refusals, numerical-verification checks)
must be identical. The measured quantities must agree within tolerances far below the acceptance margins:

  * bar displacement in hand           |delta| <= 1 mm        (acceptance bound is one 14 mm shaft radius)
  * hand support / floor ratios         |delta| <= 0.01        (1 % of bar / system weight)
  * energy-ledger relative residual     |delta| <= 0.005      (acceptance bound 1 % of gross flux)
  * energy-ledger observed order        both within 1 +/- 0.1 (first-order integrator residual)
  * bar trajectory refinement           both platforms: differences < 1 mm and decreasing with dt. The ratio of
                                        two ~1e-5 m differences is noise-amplified by contact chatter across
                                        platforms (hosted measurement 1.88 vs 2.37), so it is reported, not gated.
  * physical negative controls must establish the required contact-loss or actuator-capacity mechanism.
    Their event times must agree within 50 ms. The release also requires a qualified pre-release hold.
  * frame-level adversarial controls must refuse for the same declared mechanism.
  * Git commit, tree, source, solver, intervention and declared model must match exactly.
    The selected compiled parameters also match exactly except geometry-quaternion components,
    which may differ by one adjacent binary64 value in the pinned environment.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

from biosyngen_benchmark.negative_signature import (
    ADVERSARIAL_EXPECTATIONS, CAPACITY, CAPACITY_SCALE, RELEASE, REQUIRED_EVENTS,
    adversarial_key, compare_case_signatures, finite_number,
)
from scripts.res624_receipt import EVALUATOR, runtime_source_sha256, source_identity

TOL = dict(displacement_m=1e-3, ratio=1e-2, energy_relative=5e-3, trajectory_m=1e-3,
           failure_onset_s=5e-2, pre_failure_support=1e-2, pre_failure_displacement_m=1e-3)


def load(root, name, platform):
    return json.loads((Path(root)/f"human-v2-receiving-{platform}"/name).read_text(encoding="utf-8"))


def source_problems(platform, receipt, canonical, permitted):
    if not isinstance(receipt, dict):
        return [f"{platform} source receipt missing"]
    problems = [f"{platform} receipt {key} differs from checkout" for key, value in canonical.items()
                if receipt.get(key) != value]
    if receipt.get("worktree_clean") is not True or receipt.get("uncommitted_outside_evidence") != []:
        problems.append(f"{platform} receipt does not certify a clean source checkout")
    evaluator = receipt.get("evaluator")
    expected_evaluator = {p: canonical["source_sha256"][p] for p in EVALUATOR}
    if not isinstance(evaluator, dict) or evaluator.get("sha256") != expected_evaluator:
        problems.append(f"{platform} evaluator differs from checkout")
    runtime = receipt.get("runtime_source_sha256")
    if not isinstance(runtime, dict) or runtime.keys() != permitted.keys() or any(
        not isinstance(runtime[p], str) or runtime[p] not in allowed for p, allowed in permitted.items()
    ):
        problems.append(f"{platform} runtime source differs from checkout")
    return problems


def model_problems(name, model_a, model_b, deltas):
    fields = ("declared_spec", "declared_mjcf_sha256", "exact_parameter_set_sha256", "solver", "nbody", "ngeom", "nu")
    if not all(isinstance(m, dict) and all(m.get(k) for k in fields) for m in (model_a, model_b)):
        return [f"{name} model identity is incomplete"]
    for m in (model_a, model_b):
        for key in ("declared_mjcf_sha256", "parameter_set_sha256", "exact_parameter_set_sha256"):
            if not isinstance(m.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", m[key]):
                return [f"{name} malformed model digest: {key}"]
        quats = m.get("geom_quat")
        if (type(m["ngeom"]) is not int or m["ngeom"] <= 0 or not isinstance(quats, list)
                or len(quats) != m["ngeom"] or any(
                    not isinstance(q, list) or len(q) != 4 or not all(finite_number(v) for v in q)
                    or abs(math.hypot(*q) - 1.0) > 4 * math.ulp(1.0) for q in quats
                )):
            return [f"{name} compiled geom_quat missing or invalid"]
    problems = [f"{name} model {key} differs" for key in fields if model_a[key] != model_b[key]]
    if problems:
        return problems
    pairs = [(u, v) for qa, qb in zip(model_a["geom_quat"], model_b["geom_quat"])
             for u, v in zip(qa, qb)]
    deltas[f"{name}.compiled_geom_quat"] = max(abs(u - v) for u, v in pairs)
    if any(u != v and math.nextafter(u, v) != v for u, v in pairs):
        problems.append(f"{name} compiled geom_quat differs by more than one adjacent binary64 value")
    if (model_a["parameter_set_sha256"] == model_b["parameter_set_sha256"]) != all(u == v for u, v in pairs):
        problems.append(f"{name} raw compiled digest is inconsistent with compared model evidence")
    return problems


def compare(root):
    try:
        return _compare(root)
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError) as exc:
        return dict(outcome="PLATFORM_COMPARISON_FAILED", problems=[f"invalid comparison evidence: {exc}"])


def _compare(root):
    plats = sorted(p.name.removeprefix("human-v2-receiving-") for p in Path(root).glob("human-v2-receiving-*"))
    systems = {"ubuntu-24.04": "Linux-", "windows-latest": "Windows-"}
    if set(plats) != systems.keys():
        return dict(outcome="PLATFORM_COMPARISON_FAILED", reason=f"expected Ubuntu and Windows artifacts, found {plats}")
    a, b = plats
    problems, deltas = [], {}
    qa, qb = (load(root, "qualification/receiving_qualification.json", p) for p in plats)
    na, nb = (load(root, "gateF/numerical_verification.json", p) for p in plats)
    canonical, permitted = source_identity()
    for plat, q, n in ((a, qa, na), (b, qb, nb)):
        problems.extend(source_problems(f"{plat} qualification", q.get("receipt"), canonical, permitted))
        problems.extend(source_problems(f"{plat} numerical verification", n.get("receipt"), canonical, permitted))
        for evidence in (q, n):
            if not str((evidence.get("receipt") or {}).get("platform")).startswith(systems[plat]):
                problems.append(f"{plat} artifact platform does not match its receipt")
    if problems:
        return dict(outcome="PLATFORM_COMPARISON_FAILED", platforms=plats, problems=problems)
    for key in ("head", "mujoco", "scipy", "numpy"):
        if qa["receipt"][key] != qb["receipt"][key]:
            problems.append(f"receipt {key} differs: {qa['receipt'][key]} vs {qb['receipt'][key]}")
    for plat, q in ((a, qa), (b, qb)):
        if q.get("final_verdict") != "OVERALL_DECLARED_SCOPE_QUALIFIED":
            problems.append(f"{plat} overall declared scope did not qualify")
        if not REQUIRED_EVENTS.keys() <= q["cases"].keys():
            problems.append(f"{plat} required physical negative cases missing")
    ma, mb = (q["receipt"].get("models") or {} for q in (qa, qb))
    for name in sorted(set(qa["cases"]) | set(qb["cases"])):
        ca, cb = qa["cases"].get(name), qb["cases"].get(name)
        if ca is None or cb is None:
            problems.append(f"case {name} missing on one platform")
            continue
        problems.extend(model_problems(name, ma.get(name), mb.get(name), deltas))
        ia, ib = ca.get("intervention"), cb.get("intervention")
        if not isinstance(ia, dict) or not isinstance(ib, dict) or ia.keys() != {"modifier", "duration_s", "controls"} or ia != ib:
            problems.append(f"{name} intervention missing or differs")
        if name == CAPACITY and ia != {"modifier": ["arm_capacity", CAPACITY_SCALE], "duration_s": 1.0, "controls": {}}:
            problems.append(f"{name} intervention does not match the preregistered capacity challenge")
        if name == RELEASE and ia != {"modifier": None, "duration_s": 2.0, "controls": {"release_at_s": 1.0}}:
            problems.append(f"{name} intervention does not match the preregistered release challenge")
        if ca.get("expectation_met") is not True or cb.get("expectation_met") is not True:
            problems.append(f"{name} qualification expectation failed or missing")
        negative = name in REQUIRED_EVENTS
        if negative:
            for k in ("static_verdict", "expectation_met"):
                if ca[k] != cb[k]:
                    problems.append(f"{name}.{k}: {ca[k]} vs {cb[k]}")
            problems += [f"{name}: {p}" for p in compare_case_signatures(
                ca.get("failure_signature"), cb.get("failure_signature"),
                onset_tolerance_s=TOL["failure_onset_s"], support_tolerance=TOL["pre_failure_support"],
                displacement_tolerance_m=TOL["pre_failure_displacement_m"])]
            for plat, q, c, model in ((a, qa, ca, ma.get(name)), (b, qb, cb, mb.get(name))):
                receipt = q["receipt"]
                signature = c.get("failure_signature")
                expected_identity = {k: receipt.get(k) for k in ("head", "mujoco", "scipy", "numpy")}
                expected_identity.update(evaluator=receipt["evaluator"]["sha256"],
                                         controller=(receipt.get("controller") or {}).get("identity"),
                                         model_parameter_set_sha256=(model or {}).get("parameter_set_sha256"))
                if not isinstance(signature, dict) or signature.get("identity") != expected_identity:
                    problems.append(f"{plat} {name} negative identity does not match its qualification receipt")
                elif name == CAPACITY and c.get("static_verdict") != "ACTUATOR_INFEASIBLE":
                    problems.append(f"{plat} {name} static verdict does not establish actuator infeasibility")
                elif name == CAPACITY:
                    witness = signature.get("arm_saturation") or {}
                    actuator = witness.get("actuator")
                    nominal = receipt["models"]["nominal_2s"]["actuator_capacity_nm"].get(actuator)
                    reduced = model["actuator_capacity_nm"].get(actuator)
                    if not finite_number(nominal) or not finite_number(reduced) or not (
                        witness.get("capacity") == reduced == nominal*CAPACITY_SCALE
                    ):
                        problems.append(f"{plat} {name} saturation capacity does not match the declared intervention")
                elif name == RELEASE and signature.get("commanded_transition_s") != c["intervention"]["controls"].get("release_at_s"):
                    problems.append(f"{plat} {name} release command does not match its qualification receipt")
            fa = (ca.get("failure_signature") or {}).get("first_event") or {}
            fb = (cb.get("failure_signature") or {}).get("first_event") or {}
            if finite_number(fa.get("t_s")) and finite_number(fb.get("t_s")):
                deltas[f"{name}.failure_onset_s"] = abs(float(fa["t_s"])-float(fb["t_s"]))
            pa = (ca.get("failure_signature") or {}).get("qualified_prefix") or {}
            pb = (cb.get("failure_signature") or {}).get("qualified_prefix") or {}
            if finite_number(pa.get("support_ratio")) and finite_number(pb.get("support_ratio")):
                deltas[f"{name}.pre_failure_support"] = abs(float(pa["support_ratio"])-float(pb["support_ratio"]))
        else:
            if any(c.get("expectation") != "QUALIFIED" or c.get("outcome") != "RECEIVING_HOLD_QUALIFIED" for c in (ca, cb)):
                problems.append(f"{name} positive hold did not qualify")
            for k in ("static_verdict", "outcome", "all_failures"):
                if ca[k] != cb[k]:
                    problems.append(f"{name}.{k}: {ca[k]} vs {cb[k]}")
            ea, eb = ca["evidence"], cb["evidence"]
            for k, tol in (("bar_displacement_in_hand_m", TOL["displacement_m"]), ("hand_support_ratio_mean", TOL["ratio"]),
                           ("floor_vertical_over_weight_mean", TOL["ratio"])):
                if finite_number(ea.get(k)) and finite_number(eb.get(k)):
                    d = abs(ea[k]-eb[k])
                    deltas[f"{name}.{k}"] = d
                    if d > tol:
                        problems.append(f"{name}.{k} differs by {d:.3e} > {tol}")
                else:
                    problems.append(f"{name}.{k} missing or nonfinite")
    adversarial_names = set(qa.get("adversarial", {})) | set(qb.get("adversarial", {})) | ADVERSARIAL_EXPECTATIONS.keys()
    for name in sorted(adversarial_names):
        aa = (qa.get("adversarial") or {}).get(name)
        ab = (qb.get("adversarial") or {}).get(name)
        if aa is None or ab is None:
            problems.append(f"adversarial {name} missing on one platform")
            continue
        ka = adversarial_key(name, aa.get("signature"), aa.get("diagnostics"))
        kb = adversarial_key(name, ab.get("signature"), ab.get("diagnostics"))
        if ka is None or kb is None or ka != kb:
            problems.append(f"adversarial {name} mechanism missing or differs: {ka} vs {kb}")
    if na["checks"] != nb["checks"] or not na["checks"] or any(v is not True for v in na["checks"].values()):
        problems.append("numerical-verification checks failed, missing or differ")
    energy = [n["energy"].get("relative_to_gross_flux") for n in (na, nb)]
    if all(finite_number(x) for x in energy):
        deltas["energy"] = abs(energy[0]-energy[1])
        if deltas["energy"] > TOL["energy_relative"]:
            problems.append(f"energy differs by {deltas['energy']:.3e}")
    else:
        problems.append("energy residual missing or nonfinite")
    for plat, n in ((a, na), (b, nb)):
        order = n["energy_refinement"]["observed_order"]
        if len(order) != 2 or not all(finite_number(o) and abs(o-1) <= .1 for o in order):
            problems.append(f"{plat} energy-ledger observed order {order} not 1 +/- 0.1")
        t = n["timestep_refinement"]
        d1, d2 = t["bar_traj_max_diff_1ms_vs_0p5ms_m"], t["bar_traj_max_diff_0p5ms_vs_0p25ms_m"]
        if not all(finite_number(x) for x in (d1, d2)) or not 0 <= d2 < d1 < TOL["trajectory_m"]:
            problems.append(f"{plat} trajectory refinement not converging below 1 mm: {d1}, {d2}")
    ratios = [n["timestep_refinement"].get("observed_ratio") for n in (na, nb)]
    if all(finite_number(x) for x in ratios):
        deltas["refinement_ratio_informational"] = abs(ratios[0]-ratios[1])
    else:
        problems.append("trajectory refinement ratio missing or nonfinite")
    return dict(outcome="PLATFORMS_CONSISTENT" if not problems else "PLATFORM_COMPARISON_FAILED", platforms=plats,
                tolerances=TOL, max_deltas=deltas, problems=problems,
                bitwise_equal_numerical_fingerprint=na["fingerprint"]["sha256"] == nb["fingerprint"]["sha256"],
                note="categorical verdicts must match exactly; numeric fields within the declared tolerances; bitwise equality not required")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    _, permitted = source_identity()
    runtime_source_sha256(permitted)
    r = compare(a.root)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(r, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(json.dumps(r, indent=2))
    return 0 if r["outcome"] == "PLATFORMS_CONSISTENT" else 1


if __name__ == "__main__":
    sys.exit(main())
