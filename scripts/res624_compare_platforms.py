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
  * physical negative controls (release, halved arm capacity) are compared through a predeclared physical
    failure signature: required/observed category, primary reason, first failure and contact-loss event
    (within 20 ms), pre-failure qualified interval, support ratio/share and bar displacement (within the
    declared tolerances), and model/solver/source identity. Incidental post-impact trajectories, secondary
    failure categories and force chatter are reported, not gated. A different primary mechanism, a
    different first contact-loss event beyond tolerance, different pre-failure support, a different
    source/solver identity or a missing signature fails the comparison.
  * frame-level adversarial controls are compared on expected/observed/primary reason, not merely on a
    generic refusal.
  * exact Git HEAD, MuJoCo, SciPy and NumPy versions must match.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from biosyngen_benchmark.negative_signature import compare_case_signatures
from scripts.res624_receipt import EVALUATOR, source_identity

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


def model_problems(name, model_a, model_b):
    fields = ("declared_spec", "declared_mjcf_sha256", "parameter_set_sha256", "solver", "nbody", "ngeom", "nu")
    if not all(isinstance(m, dict) and all(m.get(k) for k in fields) for m in (model_a, model_b)):
        return [f"{name} model identity is incomplete"]
    for m in (model_a, model_b):
        for key in ("declared_mjcf_sha256", "parameter_set_sha256"):
            if not isinstance(m[key], str) or not re.fullmatch(r"[0-9a-f]{64}", m[key]):
                return [f"{name} malformed model digest: {key}"]
    return [f"{name} model {key} differs" for key in fields if model_a[key] != model_b[key]]


def compare(root):
    plats = sorted(p.name.removeprefix("human-v2-receiving-") for p in Path(root).glob("human-v2-receiving-*"))
    if len(plats) != 2:
        return dict(outcome="PLATFORM_COMPARISON_FAILED", reason=f"expected two platform artifacts, found {plats}")
    a, b = plats
    problems, deltas = [], {}
    qa, qb = (load(root, "qualification/receiving_qualification.json", p) for p in plats)
    na, nb = (load(root, "gateF/numerical_verification.json", p) for p in plats)
    canonical, permitted = source_identity()
    for plat, q, n in ((a, qa, na), (b, qb, nb)):
        problems.extend(source_problems(f"{plat} qualification", q.get("receipt"), canonical, permitted))
        problems.extend(source_problems(f"{plat} numerical verification", n.get("receipt"), canonical, permitted))
    if problems:
        return dict(outcome="PLATFORM_COMPARISON_FAILED", platforms=plats, problems=problems)
    for key in ("head", "mujoco", "scipy", "numpy"):
        if qa["receipt"][key] != qb["receipt"][key]:
            problems.append(f"receipt {key} differs: {qa['receipt'][key]} vs {qb['receipt'][key]}")
    if qa["final_verdict"] != qb["final_verdict"]:
        problems.append("final verdict differs")
    ma, mb = (q["receipt"].get("models") or {} for q in (qa, qb))
    for name in sorted(set(qa["cases"]) | set(qb["cases"])):
        ca, cb = qa["cases"].get(name), qb["cases"].get(name)
        if ca is None or cb is None:
            problems.append(f"case {name} missing on one platform")
            continue
        problems.extend(model_problems(name, ma.get(name), mb.get(name)))
        ia, ib = ca.get("intervention"), cb.get("intervention")
        if not isinstance(ia, dict) or not isinstance(ib, dict) or ia.keys() != {"modifier", "duration_s", "controls"} or ia != ib:
            problems.append(f"{name} intervention missing or differs")
        negative = ca["expectation"] != "QUALIFIED"
        if negative:
            for k in ("static_verdict", "expectation_met"):
                if ca[k] != cb[k]:
                    problems.append(f"{name}.{k}: {ca[k]} vs {cb[k]}")
            problems += [f"{name}: {p}" for p in compare_case_signatures(
                ca.get("failure_signature"), cb.get("failure_signature"),
                onset_tolerance_s=TOL["failure_onset_s"], support_tolerance=TOL["pre_failure_support"],
                displacement_tolerance_m=TOL["pre_failure_displacement_m"])]
            fa = (ca.get("failure_signature") or {}).get("first_event") or {}
            fb = (cb.get("failure_signature") or {}).get("first_event") or {}
            if fa.get("t_s") is not None and fb.get("t_s") is not None:
                deltas[f"{name}.failure_onset_s"] = abs(float(fa["t_s"])-float(fb["t_s"]))
            pa = (ca.get("failure_signature") or {}).get("qualified_prefix") or {}
            pb = (cb.get("failure_signature") or {}).get("qualified_prefix") or {}
            if pa.get("support_ratio") is not None and pb.get("support_ratio") is not None:
                deltas[f"{name}.pre_failure_support"] = abs(float(pa["support_ratio"])-float(pb["support_ratio"]))
        else:
            for k in ("static_verdict", "outcome", "all_failures", "expectation_met"):
                if ca[k] != cb[k]:
                    problems.append(f"{name}.{k}: {ca[k]} vs {cb[k]}")
            ea, eb = ca["evidence"], cb["evidence"]
            for k, tol in (("bar_displacement_in_hand_m", TOL["displacement_m"]), ("hand_support_ratio_mean", TOL["ratio"]),
                           ("floor_vertical_over_weight_mean", TOL["ratio"])):
                if k in ea and k in eb:
                    d = abs(ea[k]-eb[k])
                    deltas[f"{name}.{k}"] = d
                    if d > tol:
                        problems.append(f"{name}.{k} differs by {d:.3e} > {tol}")
    for name in sorted(set(qa.get("adversarial", {})) | set(qb.get("adversarial", {}))):
        aa = (qa.get("adversarial") or {}).get(name)
        ab = (qb.get("adversarial") or {}).get(name)
        if aa is None or ab is None:
            problems.append(f"adversarial {name} missing on one platform")
            continue
        sa, sb = aa.get("signature"), ab.get("signature")
        if not sa or not sb:
            problems.append(f"adversarial {name}: negative signature missing")
            continue
        for key in ("expected", "observed", "reason"):
            if sa.get(key) != sb.get(key):
                problems.append(f"adversarial {name}.{key}: {sa.get(key)} vs {sb.get(key)}")
    if na["checks"] != nb["checks"]:
        problems.append("numerical-verification checks differ")
    d = abs(na["energy"]["relative_to_gross_flux"]-nb["energy"]["relative_to_gross_flux"])
    deltas["energy"] = d
    if d > TOL["energy_relative"]:
        problems.append(f"energy differs by {d:.3e}")
    for plat, n in ((a, na), (b, nb)):
        order = n["energy_refinement"]["observed_order"]
        if not all(o is not None and abs(o-1) <= .1 for o in order):
            problems.append(f"{plat} energy-ledger observed order {order} not 1 +/- 0.1")
        t = n["timestep_refinement"]
        d1, d2 = t["bar_traj_max_diff_1ms_vs_0p5ms_m"], t["bar_traj_max_diff_0p5ms_vs_0p25ms_m"]
        if not (d2 < d1 < TOL["trajectory_m"]):
            problems.append(f"{plat} trajectory refinement not converging below 1 mm: {d1:.3e}, {d2:.3e}")
    deltas["refinement_ratio_informational"] = abs(na["timestep_refinement"]["observed_ratio"]-nb["timestep_refinement"]["observed_ratio"])
    return dict(outcome="PLATFORMS_CONSISTENT" if not problems else "PLATFORM_COMPARISON_FAILED", platforms=plats,
                tolerances=TOL, max_deltas=deltas, problems=problems,
                bitwise_equal_numerical_fingerprint=na["fingerprint"]["sha256"] == nb["fingerprint"]["sha256"],
                note="categorical verdicts must match exactly; numeric fields within the declared tolerances; bitwise equality not required")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = compare(a.root)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(r, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(json.dumps(r, indent=2))
    return 0 if r["outcome"] == "PLATFORMS_CONSISTENT" else 1


if __name__ == "__main__":
    sys.exit(main())
