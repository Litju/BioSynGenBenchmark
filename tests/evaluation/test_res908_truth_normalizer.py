"""RES-908 truth-reference normalizer tests (version 1.1).

Catalog entries use the steward layout original_relative_path = TRUTH/<case_id>/<file>. Planar references come
from the producer's own export_case run in a temp directory; spatial references are built per the writer code
(MuJoCo is not run) and bound by a key-literal guard. No protected lake path is read.
"""

import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from biosyngen.i2.paired_export import export_case  # noqa: E402  (producer writer, synthetic inputs only)
from evaluation.res908 import truth_normalizer as TN  # noqa: E402

PAIRED = (REPO / "biosyngen/i2/paired_export.py").read_text(encoding="utf-8")
SPATIAL = (REPO / "scripts/export_spatial_hold_observations.py").read_text(encoding="utf-8")


def _cat(case_id, name, data, role, media):
    """A catalog-shaped entry: name is the steward original_relative_path."""
    return {"name": f"TRUTH/{case_id}/{name}", "role": role, "bytes": data,
            "sha256": hashlib.sha256(data).hexdigest(), "media_type": media}


def _files_from_truth(truth_dir, case_id, names_roles):
    return {role: _cat(case_id, name, (truth_dir / name).read_bytes(), role, media)
            for name, role, media in names_roles}


class WriterKeyBinding(unittest.TestCase):
    def test_planar_keys_are_written_by_the_producer(self):
        for literal in ('"physics_times_s"', '"lpt_true_sample_times_s"', '"force_true_sample_times_s"',
                        '"clocks"', '"attachment_vertical_m"', '"mathematical_motion_start_s"', '"bottom_s"',
                        '"motion_end_s"', '"reference_attachment"', '"source_manifest_sha256"'):
            self.assertIn(literal, PAIRED, literal)

    def test_spatial_keys_are_written_by_the_producer(self):
        for literal in ('"frames"', '"lpt_true_times_s"', '"force_true_times_s"', '"force_clock"', '"lpt_clock"',
                        '"controls"', '"release_at_s"', '"source_manifest_sha256"', '"attachment_local_m"',
                        '"anchor_world_m"', '"routing"'):
            self.assertIn(literal, SPATIAL, literal)


class PlanarGuideWriterRoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        export_case(self.root, protocol="guided_vertical", seed=1, case_id="trial")
        self.truth = self.root / "TRUTH" / "trial"
        self.ref = json.loads((self.truth / "reference.json").read_bytes())
        self.manifest = (self.root / "SOURCE" / "trial" / "manifest.json").read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def _files(self):
        return _files_from_truth(self.truth, "trial", [
            ("checksums.sha256", "truth-checksums", "text/plain"),
            ("reference.json", "truth-reference", "application/json"),
            ("support_intervals.csv", "truth-support-intervals", "text/csv")])

    def test_guide_normalizes_from_the_written_reference(self):
        norm = TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", self._files(), self.manifest, case_id="trial")
        self.assertEqual(norm["clocks"]["lpt"]["offset_s"], self.ref["clocks"]["lpt"]["offset_s"])
        self.assertAlmostEqual(norm["clocks"]["force"]["rate_scale"], 1 + self.ref["clocks"]["force"]["drift_ppm"] * 1e-6)
        self.assertEqual(norm["event_reference"]["bottom_s"], self.ref["events"]["bottom_s"])
        self.assertEqual(norm["comparability"]["CLOCK_CONTAINMENT_B"], TN.COMPARABLE)
        self.assertEqual(norm["comparability"]["FORCE_STATS_B_MODEL"], TN.MODEL_MISMATCH)
        self.assertEqual(norm["normalizer"], {"id": TN.NORMALIZER_ID, "version": "1.1"})
        self.assertEqual(sorted(norm["checksum_check"]["checked_files"]), ["reference.json", "support_intervals.csv"])

    def test_planar_source_manifest_binding_is_checked(self):
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", self._files(), self.manifest + b" ", case_id="trial")

    def test_catalog_path_must_bind_to_the_case(self):
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", self._files(), self.manifest, case_id="other")

    def test_checksum_tamper_refused(self):
        files = self._files()
        files["truth-support-intervals"] = _cat("trial", "support_intervals.csv",
                                                files["truth-support-intervals"]["bytes"] + b"x",
                                                "truth-support-intervals", "text/csv")
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", files, self.manifest, case_id="trial")

    def test_missing_role_refused(self):
        files = self._files()
        del files["truth-support-intervals"]
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", files, self.manifest, case_id="trial")

    def test_case_id_is_required(self):
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", self._files(), self.manifest)


class PlanarCableWriterRoundTrip(unittest.TestCase):
    def test_deadlift_cable_reference_normalizes_with_zero_sample_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            export_case(root, protocol="deadlift", seed=1, case_id="fixture")
            truth = root / "TRUTH" / "fixture"
            ref = json.loads((truth / "reference.json").read_bytes())
            manifest = (root / "SOURCE" / "fixture" / "manifest.json").read_bytes()
            names = [("checksums.sha256", "truth-checksums", "text/plain"),
                     ("reference.json", "truth-reference", "application/json"),
                     ("support_intervals.csv", "truth-support-intervals", "text/csv"),
                     ("model_events.json", "truth-model-events", "application/json"),
                     ("context_qualification.json", "truth-context-qualification", "application/json"),
                     ("mechanics_submission.json", "truth-mechanics-submission", "application/json")]
            norm = TN.normalize_reference("PLANAR_CABLE_TAUT", _files_from_truth(truth, "fixture", names), manifest,
                                          case_id="fixture")
            dz = norm["cable_dz_true_m"]
            self.assertEqual(len(dz), len(ref["lpt_true_sample_times_s"]))
            self.assertEqual(dz[0], 0.0)
            self.assertEqual(norm["comparability"]["CABLE_CONTAINMENT_B"], TN.COMPARABLE)
            z, t = ref["attachment_vertical_m"], ref["physics_times_s"]
            expected_last = (TN._interp(t, z, ref["lpt_true_sample_times_s"][-1])
                             - TN._interp(t, z, ref["lpt_true_sample_times_s"][0]))
            self.assertAlmostEqual(dz[-1], expected_last, places=12)


class SpatialReferenceLayout(unittest.TestCase):
    """Spatial reference built per export_spatial_hold_observations.py:116-128 (no MuJoCo run)."""

    CASE = "nominal_0p3s_red_window"

    def _build(self, *, release=1.0, anchor_z=0.0, routing_len=39):
        manifest = {"case_id": self.CASE, "lpt": {"attachment_local_m": [0.0, 0.0, 0.5],
                                                  "anchor_world_m": [0.0, 0.0, anchor_z]}}
        manifest_bytes = json.dumps(manifest, sort_keys=True).encode()
        frames = [{"t": 0.001 * k, "bar_frame": {"position": [0.0, 0.0, 0.1 * 0.001 * k],
                                                 "rotation": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}} for k in range(40)]
        lpt_times = [0.001 * k for k in range(0, 40, 2)]
        reference = {"source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "frames": frames,
                     "force_true_times_s": [0.001 * k for k in range(40)], "lpt_true_times_s": lpt_times,
                     "force_clock": {"sample_period_s": 0.001, "offset_s": 0.0, "drift_ppm": 35.0, "jitter_sd_s": 0.0},
                     "lpt_clock": {"sample_period_s": 0.002, "offset_s": 0.0, "drift_ppm": -20.0, "jitter_sd_s": 0.0},
                     "routing": [{"force_on_plate_world_n": {"left": [0.0, 0.0, -10.0], "right": [0.0, 0.0, -20.0]}}
                                 for _ in range(routing_len)],
                     "mechanics_outcome": "RECEIVING_HOLD_QUALIFIED", "mechanics_refusals": [],
                     "controls": {} if release is None else {"release_at_s": release}, "static_witness": {}}
        gz = gzip.compress(json.dumps(reference, sort_keys=True, allow_nan=False, separators=(",", ":")).encode(), mtime=0)
        files = {"truth-reference": _cat(self.CASE, "reference.json.gz", gz, "truth-reference", "application/gzip"),
                 "truth-checksums": _cat(self.CASE, "checksums.sha256",
                                         f"{hashlib.sha256(gz).hexdigest()}  reference.json.gz\n".encode(),
                                         "truth-checksums", "text/plain")}
        return files, manifest_bytes

    def test_linear_motion_gives_exact_dz_and_release_time(self):
        files, manifest = self._build(release=0.02)
        norm = TN.normalize_reference("SPATIAL_RELEASE", files, manifest, case_id=self.CASE)
        self.assertEqual(norm["release_time_s"], 0.02)
        for k, value in enumerate(norm["cable_dz_true_m"]):
            self.assertAlmostEqual(value, 0.1 * 0.002 * k, places=12)
        self.assertEqual(norm["comparability"]["RELEASE_WINDOW_B"], TN.COMPARABLE)
        self.assertEqual(norm["comparability"]["FORCE_STATS_B_MODEL"], TN.COMPARABLE)
        self.assertEqual(norm["force_model"]["name"], "MODEL_REFERENCE_NOISELESS_V1")
        self.assertEqual(len(norm["latent"]["loads_n"]), 39)
        self.assertEqual(norm["latent"]["loads_n"][0], [10.0, 20.0])

    def test_anchor_offset_cancels_in_dz(self):
        files, manifest = self._build(anchor_z=-0.3)
        norm = TN.normalize_reference("SPATIAL_HOLD", files, manifest, case_id=self.CASE)
        self.assertEqual(norm["cable_dz_true_m"][0], 0.0)
        self.assertAlmostEqual(norm["cable_dz_true_m"][-1], 0.1 * 0.002 * 19, places=12)

    def test_manifest_digest_mismatch_refused(self):
        files, manifest = self._build()
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("SPATIAL_HOLD", files, manifest + b" ", case_id=self.CASE)

    def test_release_case_without_release_refused(self):
        files, manifest = self._build(release=None)
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("SPATIAL_RELEASE", files, manifest, case_id=self.CASE)

    def test_routing_must_cover_frames_minus_one(self):
        files, manifest = self._build(routing_len=38)
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("SPATIAL_HOLD", files, manifest, case_id=self.CASE)


class PublicDeclarations(unittest.TestCase):
    def test_adc_and_zero_from_declared_source(self):
        spatial = {"force": {"adc_step_n": 0.152587890625, "saturation_indices": []}, "lpt": {"zero": {"index": 0}}}
        self.assertEqual(TN.adc_declaration("SPATIAL_HOLD", spatial), (0.152587890625, []))
        self.assertEqual(TN.acquired_zero_index("SPATIAL_HOLD", spatial), 0)
        planar = {"operator_notes": json.dumps({"force_front_end": {"adc_range": [2500, 5000, 1500], "adc_bits": 16},
                                                "force_saturated_sample_indices": [7],
                                                "observed_encoder_zero_sample_index": 0})}
        step, sat = TN.adc_declaration("PLANAR_CABLE_TAUT", planar)
        self.assertAlmostEqual(step, 5000 / 32768)
        self.assertEqual(sat, [7])
        self.assertEqual(TN.acquired_zero_index("PLANAR_CABLE_TAUT", planar), 0)


if __name__ == "__main__":
    unittest.main()
