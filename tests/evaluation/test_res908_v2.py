"""RES-908 v2 evaluator tests: references, rules and pins custody, admission on materialized pins, protected custody
with binding checks (synthetic store in a temp lake), Phase B comparisons on synthetic data, verdict rule,
publication readback, and v1 preservation. Protected fixtures are synthetic; no protected lake path is read."""

import copy
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from fractions import Fraction as F  # noqa: E402

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import references as R  # noqa: E402
from evaluation.res908 import references_v2 as V  # noqa: E402
from evaluation.res908 import truth_normalizer as TN  # noqa: E402

RES908 = REPO / "evaluation" / "res908"
LAKE = Path(E2.LAKE_ROOT_DEFAULT)
V1_FILE_SHA = "b1456f47d518fd4faedfbaf227405e23d3eeec077d2bab4419b76c7f63365239"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class V1Preserved(unittest.TestCase):
    def test_v1_spec_file_and_hash_unchanged(self):
        self.assertEqual(_sha((RES908 / "spec-v1.json").read_bytes()), V1_FILE_SHA)
        self.assertEqual((RES908 / "spec-v1.sha256").read_text().split()[0], E.load_spec()["spec_sha256"])


class Identity(unittest.TestCase):
    def test_matches_numpy_little_endian_definition(self):
        import numpy as np
        values = [0.0, -0.0, 1.5, -2.25e-300, 1e308, 3.141592653589793]
        self.assertEqual(V.canonical_binary64_bytes(values), np.asarray(values, dtype="<f8").tobytes(order="C"))

    def test_rejects_non_real(self):
        with self.assertRaises(TypeError):
            V.canonical_binary64_bytes([True])
        with self.assertRaises(TypeError):
            V.canonical_binary64_bytes([1 + 2j])


class ClockA(unittest.TestCase):
    def test_endpoint_nominal_exact_and_b_fit(self):
        x = [F(0), F(1), F(2), F(3)]
        y = [F(5), F(7), F(9), F(11)]
        self.assertEqual(V.clock_nominal_from_endpoints(x, y), (F(5), F(2)))
        self.assertEqual(V.clock_b_fit([(F(5), F(2))], (F(5), F(2)), F(10, 3)), 0)
        self.assertEqual(V.clock_b_fit_window([(F(5), F(2)), (F(5) + F(1, 100), F(2))], (F(5), F(2)), F(0), F(3)),
                         F(1, 100))

    def test_binary64_one_sided(self):
        exact = F(1, 3)
        up = float(exact)
        if F(up) < exact:
            up = math.nextafter(up, math.inf)
        self.assertTrue(V.binary64_upper_ok(up, exact))
        self.assertFalse(V.binary64_upper_ok(float(exact) - 1e-6, exact))
        self.assertFalse(V.binary64_interval_contains(0.5, 0.6, F(0), F(1)))
        self.assertTrue(V.binary64_interval_contains(-0.1, 1.1, F(0), F(1)))


class CableV2(unittest.TestCase):
    def test_clamp_domain(self):
        w = F("0.000505")
        self.assertEqual(V.cable_angle_domain(F("-0.0001"), w), (True, True))
        self.assertEqual(V.cable_angle_domain(F("-0.01"), w), (True, False))
        self.assertEqual(V.cable_angle_domain(F("1.0"), w), (False, True))

    def test_clamped_nominal_zero_identity(self):
        out = V.cable_nominal_clamped_polar_v1([F("1.0"), F("0.9")], [F("0.0"), F("-0.0002")])
        self.assertEqual(out[0], 0)
        self.assertLess(abs(out[1] - F("-0.1")), F(1, 10 ** 12))

    def test_interval_v2_is_wider_than_producer_model(self):
        q, w = F("0.0001"), F("0.000505")
        lo_v2, hi_v2 = V.cable_height_interval_v2(F("0.3"), q, F("0.5"), w)
        lo_v1, hi_v1 = R.cable_height_interval(F("0.3"), q, F("0.5"), w)
        self.assertLessEqual(lo_v2, lo_v1)
        self.assertGreaterEqual(hi_v2, hi_v1)


class ForceFamilyWise(unittest.TestCase):
    def test_family_constants(self):
        self.assertEqual(V.M_FAMILY, 36)
        self.assertAlmostEqual(V.Z_FAMILY, 4.19, places=1)

    def test_monte_carlo_producer_model_respects_thresholds(self):
        rng = random.Random(7)
        n, sigma, step = 400, 0.15, 5000 / 32768
        ref = [rng.uniform(-900, 900) for _ in range(n)]
        misses = {"mean": 0, "peak": 0}
        for _ in range(300):
            obs = [round((r + rng.gauss(0, sigma)) / step) * step for r in ref]
            misses["mean"] += abs(sum(obs) / n - sum(ref) / n) > V.force_mean_threshold(sigma, n, step)
            misses["peak"] += abs(max(abs(v) for v in obs) - max(abs(v) for v in ref)) > V.force_peak_threshold(sigma, n, step)
        self.assertEqual(misses, {"mean": 0, "peak": 0})

    def test_peak_uses_the_union_bound_over_samples(self):
        self.assertGreater(V.force_peak_threshold(0.15, 6000, 0.1), V.force_mean_threshold(0.15, 6000, 0.1))
        self.assertGreater(V.force_mean_threshold(0.15, 100, 0.2, total=True), V.force_mean_threshold(0.15, 100, 0.2))


class RefusalTable(unittest.TestCase):
    def test_exact_match_and_both_failure_directions(self):
        exp = V.refusal_expectation(spatial=True)
        self.assertEqual(V.compare_refusals(exp, exp)["status"], "PASS")
        self.assertEqual(V.compare_refusals(exp - {("SCOPE_NOT_ADMITTED", "POWER")}, exp)["status"], "FAIL")
        self.assertEqual(V.compare_refusals(exp | {("X", "Y")}, exp)["status"], "FAIL")

    def test_slack_correspondence_is_explicit(self):
        self.assertEqual(V.SLACK_CODE_CORRESPONDENCE["product_code"], "CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED")


class RulesAndPins(unittest.TestCase):
    def test_committed_rules_load_and_carry_no_pins(self):
        spec, file_sha = E2.load_spec_v2()
        self.assertEqual(spec["schema"], "RES908-EVALUATION-SPEC-2.0")
        self.assertEqual(spec["derived_from"]["spec_sha256"], E.load_spec()["spec_sha256"])
        self.assertEqual(len(spec["cases"]), 8)
        for case in spec["cases"]:
            self.assertNotIn("consumer_attempt_id", case)
            self.assertRegex(case["producer_revision"], r"^[0-9a-f]{40}$")
        self.assertNotIn("consumer_revision", spec["consumer"])

    def test_rules_digest_excludes_its_own_field(self):
        spec, _ = E2.load_spec_v2()
        self.assertEqual(E2.rules_digest(spec), spec["spec_rules_sha256"])

    def test_tampered_rules_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            spec = json.loads((RES908 / "spec-v2.json").read_bytes())
            spec["claim_ceiling"] = "C2"
            (tmp / "s.json").write_bytes(E.canonical_bytes(spec))
            (tmp / "h.sha256").write_bytes((RES908 / "spec-v2.sha256").read_bytes())
            with self.assertRaises(E.SpecIntegrityError):
                E2.load_spec_v2(tmp / "s.json", tmp / "h.sha256")

    def test_pins_absent_is_refused(self):
        spec, _ = E2.load_spec_v2()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(E2.PinsRefused):
                E2.load_pins(spec, pins_path=Path(tmp) / "missing.json")


class ProtectedGate(unittest.TestCase):
    def setUp(self):
        self.spec, self.file_sha = E2.load_spec_v2()
        self.sha = self.spec["spec_rules_sha256"]

    def test_refused_without_flags(self):
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ={}, expected_sha256=self.sha)

    def test_refused_when_frozen_rules_sha_differs(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": "0" * 64}
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256=self.sha)

    def test_refused_when_expected_hash_differs(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": self.sha}
        with self.assertRaises(E.ProtectedPhaseRefused):
            E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256="1" * 64)

    def test_passes_only_with_all_three(self):
        env = {"RES908_PROTECTED_PHASE": "1", "RES908_V2_FROZEN_BY_LEAD": self.sha}
        self.assertEqual(E2.protected_gate(self.spec, self.file_sha, environ=env, expected_sha256=self.sha)["gate"], "PASSED")


# ------------------------------------------------------------------ admission on materialized pins

POLICY = {"policy_schema": "P2B-CONSUMER-PROJECTION-1.2", "key_policy_sha256": "k" * 64}


def _pins_for(spec, *, native="b" * 64, revision="a" * 40, image="img-1"):
    cases = [{"case_key": c["case_key"], "package_id": c["package_id"],
              "consumer_attempt_id": "plate2bar-" + c["package_id"][:12] + "-new-0001",
              "projection_id": "P2B-PROJ-" + c["case_key"],
              "source_manifest_sha256": c["source_manifest"]["sha256"]} for c in spec["cases"]]
    return {"kind": "RES908CohortPins", "spec_rules_sha256": spec["spec_rules_sha256"], "cases": cases,
            "consumer": {"consumer_revision": revision, "native_build": native, "image_id": image,
                         "projection_policy": POLICY}}


ISO = {"image_id": "img-1", "docker_argv_sha256": "d" * 64, "probe_summary_sha256": "p" * 64,
       "probe_passed": True}


def _records(view, iso=None, revision="a" * 40, native="b" * 64):
    """Bundle records. projection_id is the case's own pin; projection_policy is the cohort policy."""
    out = {}
    for c in view["cases"]:
        full = None if iso is None else dict(iso, native_extension_sha256=native,
                                             projection_id=c["projection_id"], projection_policy=view["consumer"]["projection_policy"])
        out[c["case_key"]] = {"attempt_id": c["consumer_attempt_id"], "package_id": c["package_id"],
                              "source_manifest_sha256": c["source_manifest"]["sha256"],
                              "consumer_revision": revision, "native_build": native, "isolation": full}
    return out


class Admission(unittest.TestCase):
    def setUp(self):
        self.spec, _ = E2.load_spec_v2()
        self.view = E2.materialize(self.spec, _pins_for(self.spec))

    def test_placeholder_view_refused(self):
        raw = E2.materialize(self.spec, _pins_for(self.spec))
        raw["consumer"]["image_id"] = "PENDING_PUBLICATION"
        self.assertEqual(E2.admit_cohort(raw, _records(raw, ISO), {})["status"], "REFUSED_ADMISSION")

    def test_isolation_required_and_complete(self):
        self.assertEqual(E2.admit_cohort(self.view, _records(self.view), {})["status"], "REFUSED_ADMISSION")
        self.assertEqual(E2.admit_cohort(self.view, _records(self.view, ISO), {})["status"], "ADMITTED")
        self.assertEqual(E2.admit_cohort(self.view, _records(self.view, dict(ISO, probe_passed=False)), {})["status"],
                         "REFUSED_ADMISSION")
        missing = {k: v for k, v in ISO.items() if k != "image_id"}
        self.assertEqual(E2.admit_cohort(self.view, _records(self.view, missing), {})["status"], "REFUSED_ADMISSION")

    def test_bundle_must_match_pinned_revision_and_image(self):
        recs = _records(self.view, ISO, revision="z" * 40)
        self.assertEqual(E2.admit_cohort(self.view, recs, {})["status"], "REFUSED_ADMISSION")
        recs = _records(self.view, dict(ISO, image_id="other"))
        self.assertEqual(E2.admit_cohort(self.view, recs, {})["status"], "REFUSED_ADMISSION")

    def test_projection_id_is_per_case_and_policy_is_cohort_shared(self):
        self.assertEqual(E2.admit_cohort(self.view, _records(self.view, ISO), {})["status"], "ADMITTED")
        recs = _records(self.view, ISO)
        recs[self.view["cases"][0]["case_key"]]["isolation"]["projection_id"] = "P2B-PROJ-other"
        self.assertEqual(E2.admit_cohort(self.view, recs, {})["status"], "REFUSED_ADMISSION")
        recs = _records(self.view, ISO)
        recs[self.view["cases"][1]["case_key"]]["isolation"]["projection_policy"] = {"policy_schema": "other"}
        self.assertEqual(E2.admit_cohort(self.view, recs, {})["status"], "REFUSED_ADMISSION")

    def test_dict_policy_is_compared_canonically(self):
        recs = _records(self.view, ISO)
        reordered = {"key_policy_sha256": "k" * 64, "policy_schema": "P2B-CONSUMER-PROJECTION-1.2"}
        for r in recs.values():
            r["isolation"]["projection_policy"] = reordered
        self.assertEqual(E2.admit_cohort(self.view, recs, {})["status"], "ADMITTED")

    def test_superseded_attempt_refused(self):
        recs = _records(self.view, ISO)
        first = self.view["cases"][0]["case_key"]
        superseded = {recs[first]["attempt_id"]: {"reason_code": "TEST"}}
        result = E2.admit_cohort(self.view, recs, superseded)
        self.assertEqual(result["status"], "REFUSED_ADMISSION")
        self.assertTrue(any("superseded" in r for r in result["reasons"]))

    @unittest.skipUnless(LAKE.exists(), "lake not present")
    def test_v1_era_bundles_refused_for_missing_isolation_json(self):
        old = copy.deepcopy(self.spec)
        old_attempts = {"827b4359": "plate2bar-68b937d411bd-17437d00-2a86e2946802",
                        "9f0b6d0a": "plate2bar-775d6ccc9310-17437d00-a6c7d469f24f",
                        "bce24d2c": "plate2bar-1bafa0c37939-17437d00-7c23481943e1",
                        "bd2bd8c0": "plate2bar-6b9df927a286-17437d00-bcd7fb8870e8",
                        "ea5349b7": "plate2bar-e226e5f3ab4e-17437d00-28b356818851",
                        "bff17ec3": "plate2bar-e80210d1da95-17437d00-041ca2e1e01b",
                        "19759f46": "plate2bar-bf0047ed8081-17437d00-4b59fa6017c3",
                        "02b17a33": "plate2bar-73ce66cf8b20-17437d00-073a1e0b11b9"}
        pins = {"kind": "RES908CohortPins", "spec_rules_sha256": old["spec_rules_sha256"],
                "cases": [{"case_key": c["case_key"], "package_id": c["package_id"],
                           "consumer_attempt_id": old_attempts[c["case_key"].split("_")[-1]],
                           "projection_id": "x", "source_manifest_sha256": c["source_manifest"]["sha256"]} for c in old["cases"]],
                "consumer": {"consumer_revision": "17437d0078a1b64e47f39c0cd757beeba9435180",
                             "native_build": "x", "image_id": "x", "projection_policy": POLICY}}
        view = E2.materialize(old, pins)
        adapter = E2.ConsumerAdapterV2({c["case_key"]: c["consumer_attempt_id"] for c in view["cases"]},
                                       {c["case_key"]: 1 for c in view["cases"]})
        records = {c["case_key"]: adapter.admission_record(c["case_key"]) for c in view["cases"]}
        result = E2.admit_cohort(view, records, E2.load_supersession(LAKE))
        self.assertEqual(result["status"], "REFUSED_ADMISSION")
        self.assertTrue(any("isolation.json absent" in r for r in result["reasons"]))


# ------------------------------------------------------------------ protected custody (synthetic store)

def _make_store(root, package_id, case_id, roles, *, expected_overrides=None, tamper=None, index_pkg=None):
    """Synthetic protected store in the steward layout: index -> catalog -> objects. Catalog paths are TRUTH/<case>/<f>."""
    objects = root / "protected/objects/sha256"
    refs = root / "protected/references"
    refs.mkdir(parents=True, exist_ok=True)

    def put(data):
        sha = _sha(data)
        p = objects / sha[:2] / sha
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return sha, len(data)

    files = []
    for name, role, media, data in roles:
        sha, size = put(data)
        if tamper and role == tamper:
            (objects / sha[:2] / sha).write_bytes(data + b" ")
        files.append({"role": role, "original_relative_path": f"TRUTH/{case_id}/{name}", "sha256": sha,
                      "bytes": size, "media_type": media})
    expected = {"case_id": case_id, "acquisition_id": "acq-1", "source_manifest_sha256": "s" * 64,
                "generation_receipt_sha256": "g" * 64, "producer_revision": "9" * 40}
    expected.update(expected_overrides or {})
    catalog = {"kind": "ProtectedReferenceCatalog", "package_id": package_id, **expected, "files": files}
    cat_bytes = E.canonical_bytes(catalog)
    cat_sha, _ = put(cat_bytes)
    (refs / f"{index_pkg or package_id}.json").write_bytes(E.canonical_bytes(
        {"kind": "ProtectedReferenceIndex", "package_id": package_id, "catalog_sha256": cat_sha}))
    return expected


PKG = "a" * 64


def _gz_reference():
    doc = {"kind": "RES908ProtectedReferenceV2"}
    return gzip.compress(json.dumps(doc).encode(), mtime=0)


class ProtectedCustody(unittest.TestCase):
    def test_loads_by_role_with_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = _make_store(Path(tmp), PKG, "case-1", [("reference.json.gz", "truth-reference", "application/gzip", _gz_reference()),
                                                          ("reference.json.gz", "truth-checksums", "text/plain", b"x")])
            loaded = E2.load_protected_reference(Path(tmp), PKG, "SPATIAL_HOLD", exp)
            self.assertEqual(loaded["producer_revision"], "9" * 40)
            self.assertEqual(loaded["files"]["truth-reference"]["name"], "TRUTH/case-1/reference.json.gz")

    def test_binding_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_store(Path(tmp), PKG, "case-1", [("r.gz", "truth-reference", "application/gzip", _gz_reference()),
                                                    ("c", "truth-checksums", "text/plain", b"x")])
            bad = {"case_id": "case-1", "acquisition_id": "acq-1", "source_manifest_sha256": "s" * 64,
                   "generation_receipt_sha256": "g" * 64, "producer_revision": "8" * 40}
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), PKG, "SPATIAL_HOLD", bad)

    def test_missing_required_role_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = _make_store(Path(tmp), PKG, "case-1", [("r.gz", "truth-reference", "application/gzip", _gz_reference())])
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), PKG, "PLANAR_CABLE_TAUT", exp)

    def test_tampered_object_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = _make_store(Path(tmp), PKG, "case-1", [("r.gz", "truth-reference", "application/gzip", _gz_reference()),
                                                          ("c", "truth-checksums", "text/plain", b"x")], tamper="truth-reference")
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), PKG, "SPATIAL_HOLD", exp)

    def test_package_mismatch_and_missing_index_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = _make_store(Path(tmp), PKG, "case-1", [("r.gz", "truth-reference", "application/gzip", _gz_reference()),
                                                          ("c", "truth-checksums", "text/plain", b"x")])
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), "b" * 64, "SPATIAL_HOLD", exp)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(E2.ProtectedReferenceRefused):
                E2.load_protected_reference(Path(tmp), PKG, "SPATIAL_HOLD", {"case_id": "x"})


class PhaseBComparisons(unittest.TestCase):
    def test_clock_containment_pass_and_fail(self):
        clocks = {"lpt": {"offset_s": 0.0, "drift_ppm": 0.0}, "force": {"offset_s": 0.0, "drift_ppm": 0.0}}
        nominal = {"nominal_alpha": "0/1", "nominal_beta": "1/1"}
        ok = E2.clock_containment_b(nominal, 1e-6, [0.0, 0.5, 1.0], clocks)
        bad = E2.clock_containment_b(nominal, 1e-6, [0.0, 0.5, 1.0],
                                     {"lpt": clocks["lpt"], "force": {"offset_s": 0.01, "drift_ppm": 0.0}})
        self.assertEqual((ok["status"], bad["status"]), ("PASS", "FAIL"))
        self.assertEqual(E2.clock_containment_b(nominal, 1e-6, [0.0], clocks)["status"], "NOT_EMITTED")

    def test_cable_containment_and_empty_window(self):
        intervals = [(0.0, 0.0), (-0.1, 0.1), (0.5, 0.6)]
        truth = [0.0, 0.0, 0.0]
        full = E2.cable_containment_b(intervals, truth)
        self.assertEqual(full["status"], "FAIL")
        self.assertAlmostEqual(full["containment_fraction"], 2 / 3)
        self.assertEqual(E2.cable_containment_b(intervals, truth, window=[0, 1])["status"], "PASS")
        self.assertEqual(E2.cable_containment_b(intervals, truth, window=[])["status"], "NOT_EMITTED")

    def test_force_stats_statistical_both_directions(self):
        n = 50
        ref = {"left": [10.0] * n, "right": [20.0] * n}
        times = [0.001 * k for k in range(n)]
        sigma, step = {"left": 0.15, "right": 0.15}, 5000 / 32768
        good = {"left": {"mean": 10.0, "peak": 10.0, "integral": None},
                "right": {"mean": 20.0, "peak": 20.0, "integral": None}, "total": {"mean": 30.0}}
        out = E2.force_stats_b(good, ref, times, sigma, step)
        self.assertEqual(out["left"]["mean"]["status"], "PASS")
        self.assertEqual(out["left"]["integral"]["status"], "NOT_EMITTED")
        bad = {"left": {"mean": 11.0, "peak": 10.0, "integral": None}}
        self.assertEqual(E2.force_stats_b(bad, ref, times, sigma, step)["left"]["mean"]["status"], "FAIL")


class VerdictRule(unittest.TestCase):
    def test_pass_only_when_every_applicable_row_passes(self):
        self.assertEqual(E2.case_verdict([("a", "PASS"), ("b", "PASS")])["verdict"], "PASS")
        self.assertEqual(E2.case_verdict([("a", "PASS"), ("b", "FAIL")])["verdict"], "FAIL")
        self.assertEqual(E2.case_verdict([("a", "PASS"), ("b", "NOT_EMITTED")])["verdict"], "INCOMPLETE")
        self.assertEqual(E2.case_verdict([("a", "PASS"), ("b", "MODEL_DOMAIN_MISMATCH_NOT_COMPARED")])["verdict"], "PASS")

    def test_limitations_are_listed_not_counted(self):
        v = E2.case_verdict([("a", "PASS"), ("b", "NOT_APPLICABLE")])
        self.assertEqual(v["verdict"], "PASS")
        self.assertEqual(v["limitations"], ["b:NOT_APPLICABLE"])
        self.assertEqual(v["applicable_rows"], 1)

    def test_empty_is_incomplete(self):
        self.assertEqual(E2.case_verdict([])["verdict"], "INCOMPLETE")


class Publication(unittest.TestCase):
    def test_readback_compares_bytes(self):
        spec_bytes = (RES908 / "spec-v2.json").read_bytes()
        outcomes = b'{"phase":"B"}\n'
        receipt = E2.build_evaluation_receipt(execution_id="res908v2-test", spec_file_sha256=_sha(spec_bytes),
                                              result_bundle_sha256="c" * 64, catalog_sha256="d" * 64,
                                              outcomes_bytes=outcomes, disposition="PROTECTED_CASE_PASS")
        receipt_bytes = E.canonical_bytes(receipt)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def put(data):
                sha = _sha(data)
                p = root / "protected/objects/sha256" / sha[:2] / sha
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
                return sha

            manifest = put(receipt_bytes)
            put(spec_bytes)
            put(outcomes)
            pub_dir = root / "evaluations/protected"
            pub_dir.mkdir(parents=True)
            (pub_dir / "res908v2-test.json").write_bytes(E.canonical_bytes(
                {"kind": "PublicationReceipt", "publication_id": "res908v2-test", "manifest": manifest,
                 "zone": "evaluations-protected", "schema_version": "1.0"}))
            self.assertEqual(E2.readback_evaluation(root, "res908v2-test", receipt_bytes, spec_bytes, outcomes)["status"],
                             "READBACK_VERIFIED")
            with self.assertRaises(RuntimeError):
                E2.readback_evaluation(root, "res908v2-test", receipt_bytes, spec_bytes, b"other")


if __name__ == "__main__":
    unittest.main()
