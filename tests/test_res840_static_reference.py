import unittest
import importlib.util

from biosyngen_benchmark.paired_source import SourceRefused

HAS_RUNTIME = all(importlib.util.find_spec(name) for name in ("mujoco", "numpy", "scipy"))
if HAS_RUNTIME:
    from scripts.res840_static_reference import static_reference
    from biosyngen.spatial.model_v2 import build_mjcf_v2
    from biosyngen.spatial.receiving_grasp_v2 import bar_frame, build_certified_candidate, qualify_static
    from biosyngen.spatial.model_v2 import HumanV2Spec
    import hashlib


@unittest.skipUnless(HAS_RUNTIME, "MuJoCo, NumPy and SciPy are required")
class StaticReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plant, _, _, _ = build_certified_candidate()
        static = qualify_static(cls.plant, include_witness=True)
        if static["verdict"] != "STATIC_EQUILIBRIUM_CERTIFIED":
            raise AssertionError(static["verdict"])
        cls.witness = {"qpos": cls.plant.data.qpos.tolist(), **{
            key: static["certificate"][key] for key in ("contact_forces", "actuator_force", "equality_force")}}
        start = cls.plant.export_frame()
        start["joint_angles"] = cls.plant.joint_angles()
        start["bar_frame"] = bar_frame(cls.plant)
        cls.reference = {"static_witness": cls.witness, "frames": [start]}
        spec = HumanV2Spec()
        cls.manifest = {"world": {"mjcf_sha256": hashlib.sha256(build_mjcf_v2(spec).encode()).hexdigest()}}

    def test_generated_static_witness_is_independently_certified(self):
        self.assertEqual(static_reference(self.manifest, self.reference), "STATIC_EQUILIBRIUM_CERTIFIED")

    def test_actuator_load_outside_capacity_is_refused(self):
        import copy
        bad = copy.deepcopy(self.reference)
        name = next(iter(bad["static_witness"]["actuator_force"]))
        bad["static_witness"]["actuator_force"][name] = 1e9
        with self.assertRaisesRegex(SourceRefused, "STATIC_ACTUATOR_CAPACITY_EXCEEDED"):
            static_reference(self.manifest, bad)

    def test_start_frame_pose_mismatch_is_refused(self):
        import copy
        bad = copy.deepcopy(self.reference)
        bad["frames"][0]["bar_frame"]["position"][0] += .01
        with self.assertRaisesRegex(SourceRefused, "STATIC_START_BAR_FRAME_MISMATCH"):
            static_reference(self.manifest, bad)

    def test_start_frame_motion_is_refused(self):
        import copy
        bad = copy.deepcopy(self.reference)
        bad["frames"][0]["bodies"][0]["v"][0] = .01
        with self.assertRaisesRegex(SourceRefused, "STATIC_START_MOTION_INVALID"):
            static_reference(self.manifest, bad)

    def test_missing_witness_is_refused(self):
        with self.assertRaisesRegex(SourceRefused, "STATIC_WITNESS_MISSING"):
            static_reference({}, {})

    def test_world_hash_must_bind_rebuilt_default_model(self):
        manifest = {"world": {"mjcf_sha256": "0" * 64}}
        reference = {"static_witness": {"qpos": []}}
        with self.assertRaisesRegex(SourceRefused, "STATIC_WORLD_HASH_MISMATCH"):
            static_reference(manifest, reference)


if __name__ == "__main__":
    unittest.main()
