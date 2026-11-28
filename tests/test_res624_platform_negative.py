"""RES-624 Gate D: negative-case failure signatures and cross-platform falsifiers."""
import copy
import hashlib
import json
import math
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


def negative_case(name, receipt):
    from biosyngen_benchmark.negative_signature import CAPACITY, REQUIRED_EVENTS, SIGNATURE_VERSION

    code, reason = REQUIRED_EVENTS[name]
    event = dict(code=code, reason=reason, t_s=.1 if name == CAPACITY else 1.006)
    signature = dict(version=SIGNATURE_VERSION, case=name, first_event=event,
                     diagnostics=dict(failures=[dict(outcome=code, reason=reason)], first_events=[event]),
                     identity={k: receipt[k] for k in ("head", "mujoco", "scipy", "numpy")})
    signature["identity"].update(evaluator=receipt["evaluator"]["sha256"],
                                 controller=receipt["controller"]["identity"],
                                 model_parameter_set_sha256="2" * 64)
    if name == CAPACITY:
        signature.update(arm_saturation_s=0., arm_saturation=dict(t_s=0., actuator="l_sh_flex", force=9.267578125,
                                                                 capacity=9.267578125),
                         static_proof=dict(code=code, bounded_status=2, unbounded_status=0, max_utilization=2.,
                                           max_generalized_residual=0., residual_tolerance=1e-7),
                         qualified_prefix=dict(duration_s=0., outcome="STATIC_ACTUATOR_INFEASIBLE"))
    else:
        signature.update(contact_loss_s=1.006, commanded_transition_s=1.,
                         qualified_prefix=dict(duration_s=.998, outcome="RECEIVING_HOLD_QUALIFIED", support_ratio=1.0003,
                                               support_share=dict(l=.4996, r=.5007), bar_displacement_m=.0004,
                                               active_frame_fraction=dict(l=1., r=1.), relative_tilt_deg=dict(l=.1, r=.1)))
    return dict(static_verdict=code if name == CAPACITY else "STATIC_EQUILIBRIUM_CERTIFIED",
                outcome="NUMERICAL_NOT_QUALIFIED", expectation="synthetic negative", expectation_met=True,
                all_failures=[], failure_signature=signature)


def adversarial():
    from biosyngen_benchmark.negative_signature import ADVERSARIAL_EXPECTATIONS, SIGNATURE_VERSION

    controls = {name: dict(signature=dict(version=SIGNATURE_VERSION, challenge=name, expected=category,
                                      observed=category, reason_codes=[reason]),
                       diagnostics=[dict(outcome=category, reason_codes=[reason], reason=[(reason, "proximal_pad", 7.4)])])
            for name, (category, reason) in ADVERSARIAL_EXPECTATIONS.items()}
    controls["hand_frames_ramp_5deg"]["signature"]["rotation_witness"] = dict(side="r", t_s=.22, limit=2., value=2.01)
    return controls


def report(platform="Linux-fixture"):
    canonical, _ = repository_source()
    receipt = dict(**copy.deepcopy(canonical), worktree_clean=True, uncommitted_outside_evidence=[],
                   mujoco="3.3.7", scipy="1.17.1", numpy="2.4.4",
                   platform=platform,
                   evaluator=dict(sha256={p: canonical["source_sha256"][p] for p in EVALUATOR}),
                   runtime_source_sha256=canonical["source_sha256"].copy(), controller=dict(identity="controller"))
    q = dict(receipt=receipt,
             final_verdict="OVERALL_DECLARED_SCOPE_QUALIFIED",
             cases=dict(nominal_2s=positive_case(), finger_release_at_1s=negative_case("finger_release_at_1s", receipt),
                        arm_capacity_half_threshold=negative_case("arm_capacity_half_threshold", receipt)),
             adversarial=adversarial(),
             contact_model_sensitivity=dict(pyramidal_cone="NUMERICAL_NOT_QUALIFIED"))
    receipt["models"] = {name: dict(declared_spec={"profile": "synthetic"}, declared_mjcf_sha256="1" * 64,
                                    parameter_set_sha256="2" * 64, exact_parameter_set_sha256="3" * 64,
                                    geom_quat=[[.7071067811865475, .7071067811865475, 0., 0.] for _ in range(48)],
                                    solver={"timestep_s": .001},
                                    actuator_capacity_nm={"l_sh_flex": 9.267578125 if name == "arm_capacity_half_threshold" else 130.},
                                    nbody=32, ngeom=48, nu=48) for name in q["cases"]}
    for name, case in q["cases"].items():
        case["intervention"] = dict(modifier=["arm_capacity", .0712890625] if name == "arm_capacity_half_threshold" else None,
                                    duration_s=1. if name == "arm_capacity_half_threshold" else 2.,
                                    controls={"release_at_s": 1.} if name == "finger_release_at_1s" else {})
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
                q, n = report("Windows-fixture" if plat == "windows-latest" else "Linux-fixture")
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
            capacity = q["cases"]["arm_capacity_half_threshold"]["failure_signature"]
            capacity["diagnostics"]["reason"] = "ANGULAR_ATTITUDE_REFERENCE_MISMATCH"
            for name in ("declared_friction_violated", "forged_pad_body_identity", "forged_pad_contact_point"):
                q["adversarial"][name]["diagnostics"][0]["reason"] = [("other eligible pad", 8.2)]
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_different_primary_mechanism_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
            first_event=dict(code="ACTUATOR_INFEASIBLE", reason="CAPACITY", t_s=1.006)))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_first_contact_loss_beyond_tolerance_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
            contact_loss_s=1.071))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_first_contact_loss_inside_tolerance_passes(self):
        def mutate(q, n):
            sig = q["cases"]["finger_release_at_1s"]["failure_signature"]
            sig["contact_loss_s"] = sig["first_event"]["t_s"] = 1.016
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_different_pre_failure_support_fails(self):
        def mutate(q, n):
            q["cases"]["finger_release_at_1s"]["failure_signature"]["qualified_prefix"].update(support_ratio=.80)
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_source_or_solver_identity_fails(self):
        r = self.run_compare(lambda q, n: q["receipt"].update(head="different"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_different_declared_model_parameters_or_intervention_fail(self):
        for key, value in (("declared_spec", {"profile": "other"}), ("declared_mjcf_sha256", "3" * 64),
                           ("parameter_set_sha256", "4" * 64), ("exact_parameter_set_sha256", "4" * 64),
                           ("solver", {"timestep_s": .002})):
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

    def test_geometry_quaternion_accepts_only_observed_roundoff(self):
        one_ulp = math.nextafter(.7071067811865475, math.inf)

        def change_component(value):
            def mutate(q, n):
                name = "finger_release_at_1s"
                model = q["receipt"]["models"][name]
                model["geom_quat"][0][0] = value
                model["parameter_set_sha256"] = "4" * 64
                q["cases"][name]["failure_signature"]["identity"]["model_parameter_set_sha256"] = "4" * 64
            return mutate

        r = self.run_compare(change_component(one_ulp))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r)
        self.assertEqual(r["max_deltas"]["finger_release_at_1s.compiled_geom_quat"], math.ulp(one_ulp))
        for invalid in (math.nextafter(one_ulp, math.inf), math.nan, 0.):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.run_compare(change_component(invalid))["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_geometry_quaternion_evidence_required_on_both_platforms(self):
        for field in ("geom_quat", "exact_parameter_set_sha256"):
            with self.subTest(field=field):
                r = self.run_compare(lambda q, n: q["receipt"]["models"]["nominal_2s"].pop(field), both=True)
                self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_missing_negative_evidence_fails(self):
        r = self.run_compare(lambda q, n: q["cases"]["arm_capacity_half_threshold"].pop("failure_signature"))
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_agreeing_invalid_signatures_fail(self):
        for field, value in (("first_event", None), ("identity", {}), ("contact_loss_s", float("nan")),
                             ("commanded_transition_s", float("inf")), ("qualified_prefix", {"duration_s": .99})):
            with self.subTest(field=field):
                result = self.run_compare(lambda q, n: q["cases"]["finger_release_at_1s"]["failure_signature"].update(
                    {field: value}), both=True)
                self.assertEqual(result["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_capacity_saturation_without_static_infeasibility_fails(self):
        def mutate(q, n):
            q["cases"]["arm_capacity_half_threshold"]["failure_signature"]["static_proof"]["bounded_status"] = 4
        result = self.run_compare(mutate, both=True)
        self.assertEqual(result["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_agreeing_fabricated_control_or_wrong_intervention_fails(self):
        def false_adversarial(q, n):
            entry = q["adversarial"]["external_support_hand_load_5pct"]
            entry["signature"].update(expected="RECEIVING_HOLD_QUALIFIED", observed="RECEIVING_HOLD_QUALIFIED")
            entry["diagnostics"][0]["outcome"] = "RECEIVING_HOLD_QUALIFIED"
        def false_capacity(q, n):
            q["cases"]["arm_capacity_half_threshold"]["intervention"]["modifier"][1] = .9
        def false_witness(q, n):
            q["cases"]["arm_capacity_half_threshold"]["failure_signature"]["arm_saturation"]["capacity"] = 1.
        def false_platform(q, n):
            q["receipt"]["platform"] = n["receipt"]["platform"] = "Linux-fixture"
        for mutation in (false_adversarial, false_capacity, false_witness, false_platform):
            with self.subTest(mutation=mutation.__name__):
                self.assertEqual(self.run_compare(mutation, both=True)["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_invalid_tolerances_fail(self):
        from biosyngen_benchmark.negative_signature import compare_case_signatures
        q, _ = report()
        signature = q["cases"]["finger_release_at_1s"]["failure_signature"]
        for value in (0, -1, float("nan"), float("inf"), "0.02"):
            with self.subTest(value=value):
                self.assertTrue(compare_case_signatures(signature, signature, onset_tolerance_s=value))

    def test_agreeing_missing_or_nonfinite_numeric_evidence_fails(self):
        def mutate(q, n):
            q["cases"]["nominal_2s"]["evidence"]["bar_displacement_in_hand_m"] = float("nan")
            n["energy"]["relative_to_gross_flux"] = float("inf")
        result = self.run_compare(mutate, both=True)
        self.assertEqual(result["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_adversarial_generic_refusal_with_different_mechanism_fails(self):
        def mutate(q, n):
            q["adversarial"]["external_support_hand_load_5pct"]["signature"].update(
                observed="GRASP_UNSUPPORTED", reason_codes=["CONTACT_SITE_SLIP_EXCEEDS_GRIP"])
        r = self.run_compare(mutate)
        self.assertEqual(r["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_hand_frame_ramp_requires_rotation_witness_across_primary_reasons(self):
        def axial_slip(q, n):
            entry = q["adversarial"]["hand_frames_ramp_5deg"]
            entry["signature"]["reason_codes"] = entry["diagnostics"][0]["reason_codes"] = ["AXIAL_SLIP_EXCEEDS_GRIP"]
        self.assertEqual(self.run_compare(axial_slip)["outcome"], "PLATFORMS_CONSISTENT")

        def no_rotation_witness(q, n):
            axial_slip(q, n)
            q["adversarial"]["hand_frames_ramp_5deg"]["signature"].pop("rotation_witness")
        self.assertEqual(self.run_compare(no_rotation_witness, both=True)["outcome"], "PLATFORM_COMPARISON_FAILED")

    def test_valid_nominal_numeric_differences_pass(self):
        r = self.run_compare(lambda q, n: q["cases"]["nominal_2s"]["evidence"].update(
            bar_displacement_in_hand_m=.0012+2e-4))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])

    def test_elliptic_cone_finding_is_not_a_platform_difference(self):
        r = self.run_compare(lambda q, n: q["contact_model_sensitivity"].update(pyramidal_cone="QUALIFIED"))
        self.assertEqual(r["outcome"], "PLATFORMS_CONSISTENT", r["problems"])


if __name__ == "__main__":
    unittest.main()
