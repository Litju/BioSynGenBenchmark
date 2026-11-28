import copy
import unittest

from scripts.replay_spatial_hold_observations import compare
from scripts.res840_observation_contract import CASES, STATIC_CERTIFIED


class RegisteredObservationTests(unittest.TestCase):
    def setUp(self):
        self.source = {"commit": "1" * 40, "tree": "2" * 40}
        cases = [dict(case=name, mechanics=outcome, source="PASS", clock="BOUNDED_CAPTURE_MAPPING",
                      force="INDEPENDENT_TRANSDUCER_REPLAY_PASS", derived_vertical="MODEL_INTERVAL_CONTAINS_REFERENCE",
                      static_equilibrium=STATIC_CERTIFIED, gaps={"force": 0, "lpt": 0},
                      plate_impulses_N_s=[1., 2.]) for name, outcome in CASES.items()]
        self.reports = [dict(source=self.source.copy(), replayed_files=37, inventory_sha256="1" * 64,
                             cases=copy.deepcopy(cases),
                             platform=platform) for platform in ("Windows", "Linux")]

    def test_compares_exact_cases_across_orderings(self):
        self.reports[1]["cases"].reverse()
        self.assertEqual(compare(self.reports, self.source)["case_count"], 4)

    def test_refuses_matching_wrong_revision_or_tree(self):
        for key in ("commit", "tree"):
            with self.subTest(key=key):
                reports = copy.deepcopy(self.reports)
                for report in reports:
                    report["source"][key] = "0" * 40
                with self.assertRaisesRegex(ValueError, "PROVENANCE_MISMATCH"):
                    compare(reports, self.source)

    def test_refuses_matching_wrong_dispositions(self):
        for key, value in (("mechanics", "RECEIVING_HOLD_QUALIFIED"),
                           ("clock", "REFUSED"), ("static_equilibrium", "STATIC_NOT_CERTIFIED"),
                           ("plate_impulses_N_s", [1., float("nan")])):
            with self.subTest(key=key):
                reports = copy.deepcopy(self.reports)
                for report in reports:
                    report["cases"][-1][key] = value
                with self.assertRaises(ValueError):
                    compare(reports, self.source)

    def test_refuses_missing_duplicate_and_substituted_cases(self):
        for operation in ("missing", "duplicate", "substitute"):
            with self.subTest(operation=operation):
                reports = copy.deepcopy(self.reports)
                cases = reports[0]["cases"]
                if operation == "missing":
                    cases.pop()
                elif operation == "duplicate":
                    cases[-1] = cases[0]
                else:
                    cases[-1]["case"] = "impostor"
                with self.assertRaisesRegex(ValueError, "CASE_INVENTORY_MISMATCH"):
                    compare(reports, self.source)
