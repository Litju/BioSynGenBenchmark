import unittest

from biosyngen_benchmark.lake import canonical
from scripts.publish_res524_lake import BOUNDED, SLACK_REFUSAL, geometry_witness, require_slack_disposition


class GuideWitnessPublicationTests(unittest.TestCase):
    def test_only_bound_public_witness_is_admitted(self):
        manifest = "a" * 64
        witness = dict(
            contract="BSMB-GUIDED-VERTICAL-GEOMETRY-1.0", status="PASS", source_manifest_sha256=manifest,
            samples_checked=12, anchor_world_m=[0, 0, 0], attachment_body_local_m=[0, 0, 0],
            motion_axis_world=[0, 0, 1], condition="TAUT_WITH_ATTACHMENT_ON_POSITIVE_VERTICAL_RAY",
            coordinate="BAR_COLLAR_Z_RELATIVE_TO_FIRST_ACQUIRED_ENCODER_READING",
            scope="IDEAL_CONSTRAINED_APPARATUS_ONLY",
        )
        case = dict(geometry_witness=witness, protocol="guided_vertical", native_counts={"lpt": 12})
        self.assertEqual(geometry_witness(case, manifest), canonical(witness))
        for changed in (None, dict(witness, source_manifest_sha256="b" * 64),
                        dict(witness, protected_reference="unexpected"), dict(witness, samples_checked=11)):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "unbound"):
                geometry_witness(dict(case, geometry_witness=changed), manifest)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            geometry_witness(dict(case, protocol="deadlift"), manifest)
        self.assertIsNone(geometry_witness(dict(case, protocol="deadlift", geometry_witness=None), manifest))

    def test_slack_is_admitted_only_as_negative_evidence(self):
        generated = dict(case_id="control", protocol="deadlift")
        checked = dict(generated, source_integrity="PASS", model_reference_status="MODEL_REFERENCE_QUALIFIED",
                       synchronization=BOUNDED, full_case_status="NOT_FULL_CASE_QUALIFIED",
                       geometry=dict(status=SLACK_REFUSAL, refusal="SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED"))
        require_slack_disposition(checked, generated)
        for changes in ({"full_case_status": "FULL_CASE_QUALIFIED"}, {"geometry": {"status": "PASS"}},
                        {"case_id": "different"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "disposition mismatch"):
                require_slack_disposition(dict(checked, **changes), generated)
