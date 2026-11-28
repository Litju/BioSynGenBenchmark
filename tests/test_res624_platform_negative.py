"""RES-624 Gate D: negative-case failure signatures and cross-platform falsifiers."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from functools import cache
from unittest.mock import patch

from scripts.res624_receipt import EVALUATOR, runtime_source_sha256, source_identity


@cache
def repository_source():
    return source_identity()


def positive_case():
    return dict(static_verdict="STATIC_EQUILIBRIUM_CERTIFIED", outcome="RECEIVING_HOLD_QUALIFIED",
                expectation="QUALIFIED", expectation_met=True, all_failures=[],
                evidence=dict(bar_displacement_in_hand_m=.0012, hand_support_ratio_mean=1.0,
                              hand_support_ratio_min=.998, floor_vertical_over_weight_mean=1.0))


def identity():
    return dict(head="h", mujoco="3.3.7", scipy="1.17.1", numpy="2.4.4",
                evaluator={"receiving": "e1"}, model_parameter_set_sha256="model", controller="c")


def negative_case(kind="capacity"):
    if kind == "capacity":
        return dict(static_verdict="ACTUATOR_INFEASIBLE", outcome="NUMERICAL_NOT_QUALIFIED",
                    expectation="REFUSED:ACTUATOR_INFEASIBLE", expectation_met=True, all_failures=[],
                    failure_signature=dict(expected="REFUSED:ACTUATOR_INFEASIBLE", observed="NUMERICAL_NOT_QUALIFIED",
                                           reason="SYSTEM_BALANCE_OPEN_UNDECLARED_LOAD",
                                           first_event=dict(code="NUMERICAL_NOT_QUALIFIED",
                                                            reason="SYSTEM_BALANCE_OPEN_UNDECLARED_LOAD", t_s=.012),
                                           contact_loss_s=.02, actuator_saturation_s=.012,
                                           qualified_prefix=dict(outcome="NUMERICAL_NOT_QUALIFIED", support_ratio=.68,
                                                                 support_share=dict(l=.40, r=.28),
                                                                 bar_displacement_m=.010),
                                           identity=identity()))
    return dict(static_verdict="STATIC_EQUILIBRIUM_CERTIFIED", outcome="NUMERICAL_NOT_QUALIFIED",
                expectation="pre-release QUALIFIED and post-release GRASP_SLIP", expectation_met=True, all_failures=[],
                failure_signature=dict(expected="pre-release QUALIFIED and post-release GRASP_SLIP",
                                       observed="NUMERICAL_NOT_QUALIFIED", reason="GRASP_SLIP",
                                       first_event=dict(code="GRASP_SLIP", reason="CONTACT_LOST", t_s=1.006),
                                       contact_loss_s=1.006, actuator_saturation_s=None,
                                       qualified_prefix=dict(outcome="RECEIVING_HOLD_QUALIFIED", support_ratio=1.0003,
                                                             support_share=dict(l=.4996, r=.5007),
                                                             bar_displacement_m=.0004),
                                       identity=identity()))


def adversarial():
    return {
        "external_support_hand_load_5pct": dict(
            expected="GRASP_UNSUPPORTED", observed="GRASP_UNSUPPORTED", reason="INSUFFICIENT_HAND_SUPPORT",
            signature=dict(expected="GRASP_UNSUPPORTED", observed="GRASP_UNSUPPORTED", reason="INSUFFICIENT_HAND_SUPPORT")),
        "declared_friction_violated": dict(
            expected="CONTACT_INADMISSIBLE", observed="CONTACT_INADMISSIBLE",
            reason="[('OUTSIDE_FRICTION_CONE', 7.4, 140.1)]",
            signature=dict(expected="CONTACT_INADMISSIBLE", observed="CONTACT_INADMISSIBLE", reason="OUTSIDE_FRICTION_CONE")),
    }


def report():
    canonical, _ = repository_source()
    receipt = dict(**copy.deepcopy(canonical), worktree_clean=True, uncommitted_outside_evidence=[],
                   mujoco="3.3.7", scipy="1.17.1", numpy="2.4.4",
                   evaluator=dict(sha256={p: canonical["source_sha256"][p] for p in EVALUATOR}),
                   runtime_source_sha256=canonical["source_sha256"].copy())
    q = dict(receipt=receipt,
             final_verdict="OVERALL_DECLARED_SCOPE_QUALIFIED",
             cases=dict(nominal_2s=positive_case(), finger_release_at_1s=negative_case("release"),
                        arm_capacity_half_threshold=negative_case("capacity")),
             adversarial=adversarial(),
             contact_model_sensitivity=dict(pyramidal_cone="NUMERICAL_NOT_QUALIFIED"))
    receipt["models"] = {name: dict(declared_spec={"profile": "synthetic"}, declared_mjcf_sha256="1" * 64,
                                    parameter_set_sha256="2" * 64, solver={"timestep_s": .001},
                                    nbody=32, ngeom=48, nu=48) for name in q["cases"]}
    for name, case in q["cases"].items():
        case["intervention"] = dict(modifier=["arm_capacity", .0712890625] if name == "arm_capacity_half_threshold" else None,
                                    duration_s=2., controls={"release_at_s": 1.} if name == "finger_release_at_1s" else {})
    n = dict(receipt=copy.deepcopy(receipt), checks=dict(x=True), energy=dict(relative_to_gross_flux=8e-5),
             timestep_refinement=dict(observed_ratio=1.94, bar_traj_max_diff_1ms_vs_0p5ms_m=1.5e-5,
                                      bar_traj_max_diff_0p5ms_vs_0p25ms_m=7.9e-6),
             energy_refinement=dict(observed_order=[1.0, 1.0]), fingerprint=dict(sha256="f"))
    return q, n


class NegativeSignatureComparison(unittest.TestCase):
    def run_compare(self, mutate=None, *, both=False):
        from scripts.res624_compare_platforms import compare
        with tempfile.TemporaryDirectory() as t:
            for plat in ("ubuntu-24.04", "windows-latest"):
                q, n = report()
                if mutate and (both or plat == "windows-latest"):
                    mutate(q, n)
                d = Path(t)/f"human-v2-receiving-{plat}"
                (d/"qualification").mkdir(parents=True)
                (d/"gateF").mkdir()
                (d/"qualification/receiving_qualification.json").write_text(json.dumps(q))
                (d/"gateF/numerical_verification.json").write_text(json.dumps(n))
            with patch("scripts.res624_compare_platforms.source_identity", repository_source):
                return compare(t)

    def test_source_checkout_line_endings_compare_as_one_identity(self):
        canonical, permitted = repository_source()
        path = "scripts/res624_receipt.py"
        variants = permitted[path] - {canonical["source_sha256"][path]}
        self.assertEqual(len(variants), 1)
        result = self.run_compare(lambda q, n: q["receipt"]["runtime_source_sha256"].update({path: next(iter(variants))}))
        self.assertEqual(result["outcome"], "PLATFORMS_CONSISTENT", result["problems"])

    def test_both_source_receipts_missing_or_forged_fail(self):
        for key in ("source_git_blobs", "source_sha256", "runtime_source_sha256", "tree", "worktree_clean", "evaluator"):
            with self.subTest(key=key):
                result = self.run_compare(lambda q, n: q["receipt"].pop(key), both=True)
                self.assertEqual(result["outcome"], "PLATFORM_COMPARISON_FAILED")
        result = self.run_compare(lambda q, n: n["receipt"]["source_git_blobs"].update({EVALUATOR[0]: "0" * 40}), both=True)
        self.assertEqual(result["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_runtime_source_rejects_changed_mixed_or_missing_bytes(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "source.py"
            valid = (b"x = 1\ny = 2\n", b"x = 1\r\ny = 2\r\n")
            permitted = {str(path): {hashlib.sha256(data).hexdigest() for data in valid}}
            for data in valid:
                path.write_bytes(data)
                self.assertIn(runtime_source_sha256(permitted)[str(path)], permitted[str(path)])
            for data in (b"x = 0\ny = 2\n", b"x = 1\r\ny = 2\n", b"x = 1\ry = 2\r"):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    runtime_source_sha256(permitted)
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                runtime_source_sha256(permitted)

    def test_noisy_post_impact_trajectory_and_secondary_categories_pass(self):
        def mutate(q, n):
            sig = q["cases"]["finger_release_at_1s"]["failure_signature"]
            sig["post_impact_trajectory"] = [0.1, 0.2, 0.3]  # not part of the signature comparison
            sig["secondary_failures"] = ["NUMERICAL_NOT_QUALIFIED:ANGULAR_MOMENTUM_REFERENCE_MISMATCH"]
            sig["support_chatter"] = 0.123
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_different_primary_mechanism_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
            reason="ACTUATOR_INFEASIBLE"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_first_contact_loss_beyond_tolerance_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
            contact_loss_s=1.071))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_first_contact_loss_inside_tolerance_passes(self):
        r = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
            contact_loss_s=1.016))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_different_pre_failure_support_fails(self):
        def mutate(q, n):
            q["cases"]["arm_capacity_half_threshold"]["failure_signature"]["qualified_prefix"].update(support_ratio=.80)
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_source_or_solver_identity_fails(self):
        r = self.run_compare(lambda q, n: q["receipt"].update(head="different"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_declared_model_parameters_or_intervention_fail(self):
        for key, value in (("declared_spec", {"profile": "other"}), ("declared_mjcf_sha256", "3" * 64),
                           ("parameter_set_sha256", "4" * 64), ("solver", {"timestep_s": .002})):
            with self.subTest(key=key):
                r = self.run_compare(lambda q, n: q["receipt"]["models"]["nominal_2s"].update({key: value}))
                self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")
        r = self.run_compare(lambda q, n: q["cases"]["arm_capacity_half_threshold"]["intervention"].update(
            modifier=["arm_capacity", .2]))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")
        r = self.run_compare(lambda q, n: q["cases"]["arm_capacity_half_threshold"]["failure_signature"]["identity"].update(
            mujoco="3.4.0"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")
        r = self.run_compare(lambda q, n: q["cases"]["arm_capacity_half_threshold"]["failure_signature"]["identity"].update(
            model_parameter_set_sha256="other"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_missing_negative_evidence_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["arm_capacity_half_threshold"].pop("failure_signature"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_adversarial_generic_refusal_with_different_mechanism_fails(self):
        def mutate(q, n):
            q["adversarial"]["external_support_hand_load_5pct"]["signature"].update(
                observed="GRASP_UNSUPPORTED", reason="CONTACT_SITE_SLIP_EXCEEDS_GRIP")
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_valid_nominal_numeric_differences_pass(self):
        r = self.run_compare(lambda q, n: q["cases"]["nominal_2s"]["evidence"].update(
            bar_displacement_in_hand_m=.0012+2e-4))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_elliptic_cone_finding_is_not_a_platform_difference(self):
        r = self.run_compare(lambda q, n: q["contact_model_sensitivity"].update(pyramidal_cone="QUALIFIED"))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])


if __name__ == "__main__":
    unittest.main()
