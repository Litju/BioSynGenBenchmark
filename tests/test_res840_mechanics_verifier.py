import importlib.util
import unittest
from unittest.mock import patch

from scripts.res840_observation_contract import CASES, HOLD, RELEASE, REFUSED, STATIC_CERTIFIED


@unittest.skipUnless(importlib.util.find_spec("scipy") and importlib.util.find_spec("numpy"),
                     "spatial verifier requires pinned SciPy and NumPy")
class MechanicsVerificationTests(unittest.TestCase):
    def setUp(self):
        from scripts import verify_spatial_hold_observations
        self.verifier = verify_spatial_hold_observations
        self.failure = dict(outcome=REFUSED, reason="BALANCE_OPEN")
        self.loss = dict(code="GRASP_SLIP", reason="CONTACT_LOST", t_s=1.02)
        self.reference = dict(frames=[dict(t=t) for t in (0., 1., 1.02)],
                              mechanics_outcome=REFUSED, mechanics_refusals=[self.failure],
                              controls=dict(release_at_s=1.))

    def result(self, failures, events):
        return dict(failures=failures, evidence=dict(first_events=events))

    def test_static_prerequisite_must_pass(self):
        with self.assertRaisesRegex(ValueError, "STATIC_PREREQUISITE_REFUSED"):
            self.verifier.mechanics_reference(RELEASE, self.reference, "STATIC_NOT_CERTIFIED")

    def test_requires_recomputed_initial_hold_and_post_release_contact_loss(self):
        whole = self.result([self.failure], [self.loss])
        initial = self.result([], [])
        with patch.object(self.verifier, "evaluate_receiving", side_effect=[whole, initial]) as evaluate:
            self.assertEqual(self.verifier.mechanics_reference(RELEASE, self.reference, STATIC_CERTIFIED), REFUSED)
            self.assertEqual(len(evaluate.call_args_list[1].args[0]), 2)
        for invalid_whole, invalid_initial in ((self.result([self.failure], []), initial),
                                                (whole, self.result([self.failure], []))):
            with self.subTest(whole=invalid_whole, initial=invalid_initial):
                with patch.object(self.verifier, "evaluate_receiving", side_effect=[invalid_whole, invalid_initial]):
                    with self.assertRaisesRegex(ValueError, "SPATIAL_RELEASE_"):
                        self.verifier.mechanics_reference(RELEASE, self.reference, STATIC_CERTIFIED)

    def test_rejects_forged_mechanics_label_and_altered_refusal(self):
        whole = self.result([self.failure], [self.loss])
        with patch.object(self.verifier, "evaluate_receiving", return_value=whole):
            with self.assertRaisesRegex(ValueError, "MECHANICS_OUTCOME_MISMATCH"):
                self.verifier.mechanics_reference(next(iter(CASES)), dict(self.reference, mechanics_outcome=HOLD),
                                                  STATIC_CERTIFIED)
            with self.assertRaisesRegex(ValueError, "MECHANICS_FAILURE_EVIDENCE_MISMATCH"):
                self.verifier.mechanics_reference(RELEASE, dict(self.reference, mechanics_refusals=[]), STATIC_CERTIFIED)
