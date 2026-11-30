"""RES-908 truth-reference normalizer tests.

Planar references are produced by running the producer's own writer (biosyngen.i2.paired_export.export_case)
in a temp directory on small synthetic inputs. The spatial reference is built per the writer code
(scripts/export_spatial_hold_observations.py) because the spatial plant needs MuJoCo; a key-literal guard
binds the normalizer's keys to the writer source text. No protected lake path is read.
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


def _entry(name, data, media="application/json", role=None):
    return {"name": name, "role": role, "bytes": data, "sha256": hashlib.sha256(data).hexdigest(),
            "media_type": media}


def _files(truth_dir, names_roles):
    """Catalog-shaped files from a producer TRUTH directory, with checksums listing every file."""
    out = {}
    for name, role, media in names_roles:
        data = (truth_dir / name).read_bytes()
        out[role] = _entry(name, data, media)
    return out


class WriterKeyBinding(unittest.TestCase):
    def test_planar_keys_are_written_by_the_producer(self):
        for literal in ('"physics_times_s"', '"lpt_true_sample_times_s"', '"force_true_sample_times_s"',
                        '"clocks"', '"attachment_vertical_m"', '"mathematical_motion_start_s"', '"bottom_s"',
                        '"motion_end_s"', '"reference_attachment"'):
            self.assertIn(literal, PAIRED, literal)

    def test_spatial_keys_are_written_by_the_producer(self):
        for literal in ('"frames"', '"lpt_true_times_s"', '"force_true_times_s"', '"force_clock"', '"lpt_clock"',
                        '"controls"', '"release_at_s"', '"source_manifest_sha256"', '"attachment_local_m"',
                        '"anchor_world_m"'):
            self.assertIn(literal, SPATIAL, literal)


class PlanarGuideWriterRoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        export_case(self.root, protocol="guided_vertical", seed=1, case_id="trial")
        self.truth = self.root / "TRUTH" / "trial"
        self.ref = json.loads((self.truth / "reference.json").read_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def _files(self):
        return _files(self.truth, [("checksums.sha256", "truth-checksums", "text/plain"),
                                   ("reference.json", "truth-reference", "application/json"),
                                   ("support_intervals.csv", "truth-support-intervals", "text/csv")])

    def test_guide_normalizes_from_the_written_reference(self):
        norm = TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", self._files())
        self.assertEqual(norm["clocks"]["lpt"]["offset_s"], self.ref["clocks"]["lpt"]["offset_s"])
        self.assertEqual(norm["clocks"]["force"]["drift_ppm"], self.ref["clocks"]["force"]["drift_ppm"])
        self.assertAlmostEqual(norm["clocks"]["force"]["rate_scale"], 1 + self.ref["clocks"]["force"]["drift_ppm"] * 1e-6)
        self.assertEqual(norm["event_reference"]["bottom_s"], self.ref["events"]["bottom_s"])
        self.assertEqual(len(norm["lpt_true_times_s"]), len(self.ref["lpt_true_sample_times_s"]))
        self.assertEqual(norm["comparability"]["CLOCK_CONTAINMENT_B"], TN.COMPARABLE)
        self.assertEqual(norm["comparability"]["FORCE_STATS_B_MODEL"], TN.MODEL_MISMATCH)
        self.assertIsNone(norm["cable_dz_true_m"])
        self.assertEqual(norm["normalizer"], {"id": TN.NORMALIZER_ID, "version": TN.NORMALIZER_VERSION})

    def test_checksum_tamper_refused(self):
        files = self._files()
        files["truth-support-intervals"] = _entry("support_intervals.csv",
                                                  files["truth-support-intervals"]["bytes"] + b"x", "text/csv")
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", files)

    def test_missing_role_refused(self):
        files = self._files()
        del files["truth-support-intervals"]
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("PLANAR_CONSTRAINED_GUIDE", files)


class PlanarCableWriterRoundTrip(unittest.TestCase):
    def test_cable_reference_normalizes_with_zero_sample_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            export_case(root, protocol="deadlift", seed=1, case_id="fixture")  # bd2bd8c0 is a deadlift (RES524 pilot index 1)
            truth = root / "TRUTH" / "fixture"
            ref = json.loads((truth / "reference.json").read_bytes())
            names = [("checksums.sha256", "truth-checksums", "text/plain"),
                     ("reference.json", "truth-reference", "application/json"),
                     ("support_intervals.csv", "truth-support-intervals", "text/csv"),
                     ("model_events.json", "truth-model-events", "application/json"),
                     ("context_qualification.json", "truth-context-qualification", "application/json"),
                     ("mechanics_submission.json", "truth-mechanics-submission", "application/json")]
            norm = TN.normalize_reference("PLANAR_CABLE_TAUT", _files(truth, names))
            dz = norm["cable_dz_true_m"]
            self.assertEqual(len(dz), len(ref["lpt_true_sample_times_s"]))
            self.assertEqual(dz[0], 0.0)
            self.assertEqual(norm["comparability"]["CABLE_CONTAINMENT_B"], TN.COMPARABLE)
            # The reference attachment height is the producer's attachment_vertical_m interpolated at the true sample times.
            z = ref["attachment_vertical_m"]
            t = ref["physics_times_s"]
            self.assertAlmostEqual(dz[-1] - (TN._interp(t, z, ref["lpt_true_sample_times_s"][-1])
                                             - TN._interp(t, z, ref["lpt_true_sample_times_s"][0])), 0.0, places=12)


class SpatialReferenceLayout(unittest.TestCase):
    """Spatial reference built per export_spatial_hold_observations.py:116-128 (no MuJoCo run)."""

    def _build(self, *, release=1.0, anchor_z=0.0, manifest_lpt=None):
        local, anchor = [0.0, 0.0, 0.5], [0.0, 0.0, anchor_z]
        manifest = {"lpt": {"attachment_local_m": local, "anchor_world_m": anchor}}
        if manifest_lpt:
            manifest["lpt"].update(manifest_lpt)
        manifest_bytes = json.dumps(manifest, sort_keys=True).encode()
        frames = [{"t": 0.001 * k, "bar_frame": {"position": [0.0, 0.0, 0.1 * 0.001 * k],
                                                 "rotation": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}}
                  for k in range(40)]
        lpt_times = [0.001 * k for k in range(0, 40, 2)]
        reference = {"source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "frames": frames,
                     "force_true_times_s": [0.001 * k for k in range(40)], "lpt_true_times_s": lpt_times,
                     "force_clock": {"sample_period_s": 0.001, "offset_s": 0.0, "drift_ppm": 35.0, "jitter_sd_s": 0.0},
                     "lpt_clock": {"sample_period_s": 0.002, "offset_s": 0.0, "drift_ppm": -20.0, "jitter_sd_s": 0.0},
                     "routing": [{"force_on_plate_world_n": {"left": [0.0, 0.0, -10.0], "right": [0.0, 0.0, -20.0]}}
                                 for _ in range(39)],
                     "mechanics_outcome": "RECEIVING_HOLD_QUALIFIED", "mechanics_refusals": [],
                     "controls": {} if release is None else {"release_at_s": release},
                     "static_witness": {}}
        payload = json.dumps(reference, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
        gz = gzip.compress(payload, mtime=0)
        files = {"truth-reference": _entry("reference.json.gz", gz, "application/gzip"),
                 "truth-checksums": _entry("checksums.sha256",
                                           f"{hashlib.sha256(gz).hexdigest()}  reference.json.gz\n".encode(), "text/plain")}
        return files, manifest_bytes

    def test_linear_motion_gives_exact_dz_and_release_time(self):
        files, manifest = self._build(release=0.02)
        norm = TN.normalize_reference("SPATIAL_RELEASE", files, manifest)
        self.assertEqual(norm["release_time_s"], 0.02)
        # z_att(t) = 0.1*t + 0.5 (rotation identity, local z = 0.5, anchor z = 0). dz_k = 0.1 (t_k - t_0).
        for k, value in enumerate(norm["cable_dz_true_m"]):
            self.assertAlmostEqual(value, 0.1 * 0.002 * k, places=12)
        self.assertEqual(norm["comparability"]["RELEASE_WINDOW_B"], TN.COMPARABLE)
        self.assertEqual(norm["comparability"]["FORCE_STATS_B_MODEL"], TN.COMPARABLE)
        self.assertEqual(norm["force_model"]["name"], "MODEL_REFERENCE_NOISELESS_V1")
        self.assertEqual(len(norm["latent"]["loads_n"]), 39)
        self.assertEqual(norm["latent"]["loads_n"][0], [10.0, 20.0])

    def test_anchor_offset_cancels_in_dz(self):
        files, manifest = self._build(anchor_z=-0.3)
        norm = TN.normalize_reference("SPATIAL_HOLD", files, manifest)
        self.assertEqual(norm["cable_dz_true_m"][0], 0.0)
        self.assertAlmostEqual(norm["cable_dz_true_m"][-1], 0.1 * 0.002 * 19, places=12)

    def test_manifest_digest_mismatch_refused(self):
        files, manifest = self._build()
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("SPATIAL_HOLD", files, manifest + b" ")

    def test_release_case_without_release_refused(self):
        files, manifest = self._build(release=None)
        with self.assertRaises(TN.NormalizationRefused):
            TN.normalize_reference("SPATIAL_RELEASE", files, manifest)


if __name__ == "__main__":
    unittest.main()
