"""Implementation tests for the frozen observation-identity rule and the guide attachment rule.

Frozen rule evidence (spec-v2.json, rules 2.0.1):
- new_consumer_outputs.expected[4] "observation identity records (A recomputed: sample_index first, last, count, gaps,
  canonical binary64 hashes of time and channel columns)"
- tolerances.T_A_IDENTITY_RECORD "sample_index first/last/count and gap count exact; canonical binary64 SHA-256 of
  time and channel columns exact"
- tolerances.T_A_SAMPLE "exact equality of binary64 values parsed from the SOURCE CSV text"
- new_consumer_outputs.expected[3] "guide attachment displacement d_i - d_0 (A exact)" and
  tolerances.T_A_GUIDE_ATTACHMENT "|d_c - (d_src_i - d_src_0)| <= 4*u*(|d_src_i| + |d_src_0|)"

Synthetic streams and records are built in the consumer's record shape. The last test reads the eight published
identity records (public bundles) and writes nothing.
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from fractions import Fraction as F  # noqa: E402

from evaluation.res908 import evaluate as E  # noqa: E402
from evaluation.res908 import evaluate_v2 as E2  # noqa: E402
from evaluation.res908 import references as R  # noqa: E402
from evaluation.res908 import references_v2 as V  # noqa: E402

LAKE = Path(E2.LAKE_ROOT_DEFAULT)


def _force_stream(n=20):
    idx = list(range(n))
    t = [0.001 * k for k in idx]
    left = [400.0 + 0.5 * k for k in idx]
    right = [390.0 - 0.25 * k for k in idx]
    return {"sample_index": idx, "time_s": t, "force_left_N": left, "force_right_N": right}


def _lpt_stream(n=10):
    idx = list(range(n))
    return {"sample_index": idx, "time_s": [0.002 * k for k in idx],
            "displacement_m": [0.0] + [0.001 * k * k for k in range(1, n)]}


def _angle_stream(n=10):
    idx = list(range(n))
    return {"sample_index": idx, "time_s": [0.002 * k for k in idx],
            "encoder_length_m": [1.0 + 1e-4 * k for k in idx], "inclination_rad": [0.2 + 1e-5 * k for k in idx],
            "slack": [k % 3 == 0 for k in idx]}


def _record(streams):
    """Consumer-shaped observation_identity.json built from the same recomputation the evaluator uses."""
    out = []
    for name, src in (("FORCE", "force"), ("LPT", "lpt"), ("ANGLE", "angle")):
        if src not in streams:
            continue
        cols = streams[src]
        exp = V.recomputed_stream_identity(cols["sample_index"], cols["time_s"],
                                           {k: v for k, v in cols.items() if k not in ("sample_index", "time_s")})
        out.append({"stream": name, "sample_index": exp["sample_index"], "gaps": exp["gaps"],
                    "canonical_binary64_sha256": exp["canonical_binary64_sha256"]})
    return {"kind": "OBSERVATION_IDENTITY", "streams": out}


class _Adapter:
    def __init__(self, record=None, guide=None):
        self._record, self._guide = record, guide

    def identity_record(self, key):
        if self._record is None:
            raise E.NotEmitted("absent")
        return self._record

    def guide_displacement(self, key):
        if self._guide is None:
            raise E.NotEmitted("absent")
        return self._guide


class RecomputedIdentity(unittest.TestCase):
    def test_contiguous_stream_fields(self):
        cols = _force_stream(5)
        rec = V.recomputed_stream_identity(cols["sample_index"], cols["time_s"],
                                           {"force_left_N": cols["force_left_N"], "force_right_N": cols["force_right_N"]})
        self.assertEqual(rec["sample_index"], {"first": 0, "last": 4, "count": 5})
        self.assertEqual(rec["gaps"], {"missing_count": 0, "monotonic_increasing": True})
        self.assertEqual(set(rec["canonical_binary64_sha256"]), {"time_s", "force_left_N", "force_right_N"})

    def test_gaps_are_counted(self):
        rec = V.recomputed_stream_identity([0, 1, 4, 5], [0.0, 0.001, 0.004, 0.005], {"x": [1.0, 2.0, 3.0, 4.0]})
        self.assertEqual(rec["gaps"]["missing_count"], 2)

    def test_boolean_flags_hash_as_binary64(self):
        cols = _angle_stream(6)
        rec = V.recomputed_stream_identity(cols["sample_index"], cols["time_s"], {"slack": cols["slack"]})
        self.assertEqual(rec["canonical_binary64_sha256"]["slack"],
                         V.canonical_binary64_sha256([1.0 if s else 0.0 for s in cols["slack"]]))

    def test_hash_changes_with_one_bit(self):
        a = V.canonical_binary64_sha256([1.0, 2.0])
        b = V.canonical_binary64_sha256([1.0, 2.0 + 2.0 ** -51])
        self.assertNotEqual(a, b)


class IdentityRows(unittest.TestCase):
    def _streams(self):
        return {"force": _force_stream(), "lpt": _lpt_stream(), "angle": _angle_stream()}

    def _rows(self, adapter, streams):
        return {r["quantity"]: r for r in E2.identity_rows({"case_key": "c"}, adapter, streams)}

    def test_matching_record_passes_all_three_rows(self):
        streams = self._streams()
        rows = self._rows(_Adapter(record=_record(streams)), streams)
        self.assertEqual({k: v["status"] for k, v in rows.items()},
                         {"OBSERVATION_IDENTITY_A": "PASS", "FORCE_SAMPLE_IDENTITY_A": "PASS", "LPT_SAMPLE_IDENTITY_A": "PASS"})

    def test_one_tampered_force_column_fails_force_rows(self):
        streams = self._streams()
        record = _record(streams)
        for stream in record["streams"]:
            if stream["stream"] == "FORCE":
                stream["canonical_binary64_sha256"]["force_right_N"] = "0" * 64
        rows = self._rows(_Adapter(record=record), streams)
        self.assertEqual(rows["OBSERVATION_IDENTITY_A"]["status"], "FAIL")
        self.assertEqual(rows["FORCE_SAMPLE_IDENTITY_A"]["status"], "FAIL")
        self.assertEqual(rows["LPT_SAMPLE_IDENTITY_A"]["status"], "PASS")

    def test_tampered_lpt_displacement_fails_only_lpt_sample_and_identity(self):
        streams = self._streams()
        record = _record(streams)
        for stream in record["streams"]:
            if stream["stream"] == "LPT":
                stream["canonical_binary64_sha256"]["displacement_m"] = "f" * 64
        rows = self._rows(_Adapter(record=record), streams)
        self.assertEqual((rows["OBSERVATION_IDENTITY_A"]["status"], rows["LPT_SAMPLE_IDENTITY_A"]["status"],
                          rows["FORCE_SAMPLE_IDENTITY_A"]["status"]), ("FAIL", "FAIL", "PASS"))

    def test_missing_stream_in_record_fails_identity(self):
        streams = self._streams()
        record = _record(streams)
        record["streams"] = [s for s in record["streams"] if s["stream"] != "ANGLE"]
        self.assertEqual(self._rows(_Adapter(record=record), streams)["OBSERVATION_IDENTITY_A"]["status"], "FAIL")

    def test_absent_record_is_not_emitted_not_fail(self):
        rows = self._rows(_Adapter(record=None), self._streams())
        self.assertEqual({v["status"] for v in rows.values()}, {"NOT_EMITTED"})

    def test_sample_count_mismatch_fails(self):
        streams = self._streams()
        record = _record(streams)
        record["streams"][0]["sample_index"]["count"] += 1
        self.assertEqual(self._rows(_Adapter(record=record), streams)["OBSERVATION_IDENTITY_A"]["status"], "FAIL")


class GuideAttachment(unittest.TestCase):
    def _case(self):
        return {"case_key": "guide"}

    def test_exact_relative_displacement_passes(self):
        lpt = {"sample_index": [0, 1, 2], "displacement_m": [0.0, -0.1, -0.2]}
        got = {"sample_index": [0, 1, 2], "displacement_m": [0.0, -0.1, -0.2]}
        row = E2.guide_attachment_row(self._case(), _Adapter(guide=got), lpt)
        self.assertEqual(row["status"], "PASS")

    def test_shifted_displacement_fails(self):
        lpt = {"sample_index": [0, 1, 2], "displacement_m": [0.0, -0.1, -0.2]}
        got = {"sample_index": [0, 1, 2], "displacement_m": [0.0, -0.1 + 1e-3, -0.2]}
        self.assertEqual(E2.guide_attachment_row(self._case(), _Adapter(guide=got), lpt)["status"], "FAIL")

    def test_absolute_not_relative_fails(self):
        lpt = {"sample_index": [0, 1], "displacement_m": [0.5, 0.4]}
        got = {"sample_index": [0, 1], "displacement_m": [0.5, 0.4]}  # absolute, not d_i - d_0
        self.assertEqual(E2.guide_attachment_row(self._case(), _Adapter(guide=got), lpt)["status"], "FAIL")

    def test_absent_artifact_is_not_emitted(self):
        row = E2.guide_attachment_row(self._case(), _Adapter(guide=None), {"sample_index": [0], "displacement_m": [0.0]})
        self.assertEqual(row["status"], "NOT_EMITTED")

    def test_tolerance_matches_frozen_formula(self):
        self.assertEqual(R.guide_attachment_tolerance(0.3, 0.1), 4 * R.U * (F(0.3) + F(0.1)))


@unittest.skipUnless(LAKE.exists(), "lake not present")
class PublishedRecords(unittest.TestCase):
    def test_eight_published_identity_records_match_the_recomputation(self):
        """Read-only check against the public bundles. Writes nothing."""
        spec, _ = E2.load_spec_v2()
        view = E2.materialize(spec, E2.load_pins(spec))
        counts = {c["case_key"]: len(E.load_source_csv(LAKE, c["source_streams"]["force"])["time_s"]) for c in view["cases"]}
        adapter = E2.ConsumerAdapterV2({c["case_key"]: c["consumer_attempt_id"] for c in view["cases"]}, counts)
        for case in view["cases"]:
            with self.subTest(case=case["case_key"]):
                rows = E2.identity_rows(case, adapter, E2.source_streams(LAKE, case))
                self.assertEqual(set({r["quantity"]: r["status"] for r in rows}.values()), {"PASS"})


if __name__ == "__main__":
    unittest.main()
