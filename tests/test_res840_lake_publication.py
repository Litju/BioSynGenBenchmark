import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from biosyngen_benchmark.lake import Lake, canonical, digest, fingerprint
from scripts.publish_res840_lake import publish, replica_inventory
from scripts.res840_observation_contract import CASES


class SpatialLakePublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run = self.root / "run"
        self.run.mkdir()
        self.source = {"commit": "1" * 40, "tree": "2" * 40}
        rows = [dict(case=name, mechanics=mechanics, source="PASS", clock="BOUNDED_CAPTURE_MAPPING",
                     force="INDEPENDENT_TRANSDUCER_REPLAY_PASS", derived_vertical="MODEL_INTERVAL_CONTAINS_REFERENCE",
                     gaps={"force": 0, "lpt": 0}, plate_impulses_N_s=[1., 2.],
                     static_equilibrium="STATIC_EQUILIBRIUM_CERTIFIED") for name, mechanics in CASES.items()]
        for replica in ("a", "b"):
            base = self.run / replica
            base.mkdir()
            for name in ("SOURCE", "DIAGNOSTICS", "TRUTH"):
                (base / name).mkdir()
            run_cases = []
            for row in rows:
                name = row["case"]
                source = base / "SOURCE" / name
                diagnostic = base / "DIAGNOSTICS" / name
                source.mkdir()
                diagnostic.mkdir()
                manifest = {"profile_id": "BSMB-SPATIAL-HOLD-FORCE-LPT-1.0", "case_id": name,
                            "world": {**self.source, "model_id": "model", "model_version": "2",
                                "mjcf_sha256": "3" * 64, "timestep_s": .001, "integrator": 1, "solver": 1,
                                "cone": 1, "solver_tolerance": .001, "mujoco": "x", "numpy": "x", "scipy": "x"}}
                (source / "manifest.json").write_bytes(canonical(manifest))
                (source / "checksums.sha256").write_text("synthetic fixture\n", encoding="utf-8")
                (diagnostic / "capture_authority.json").write_bytes(canonical({"case": name}))
                run_cases.append({"case": name, "mechanics": row["mechanics"],
                                  "source_manifest_sha256": fingerprint(source / "manifest.json")[0]})
            for index in range(24):
                (base / "TRUTH" / f"protected-{index}.json").write_text("protected\n", encoding="utf-8")
            (base / "run.json").write_bytes(canonical({"source": self.source, "cases": run_cases}))
        files = replica_inventory(self.run / "a")
        self.summary = {"source": self.source, "platform": "Linux", "replayed_files": 37, "cases": rows,
                        "inventory_sha256": digest(canonical({path: item["sha256"] for path, item in files.items()}))}
        self.summary_path = self.run / "summary.json"
        self.summary_path.write_bytes(canonical(self.summary))
        self.summary_sha = digest(self.summary_path.read_bytes())
        self.lake = Lake(self.root / "lake")
        self.lake.initialize()

    def test_publishes_source_and_refusal_without_truth(self):
        with patch("scripts.publish_res840_lake.revision_tree", return_value=self.source["tree"]), \
                patch("scripts.publish_res840_lake.verify_spatial_source", side_effect=lambda root, name:
                   (root / "SOURCE" / name, json.loads((root / "SOURCE" / name / "manifest.json").read_text()),
                    None, None, None)), patch("scripts.publish_res840_lake.executable_digest", return_value="4" * 64):
            result = publish(self.lake, self.run, self.summary_sha, "1")
        packages = [self.lake.get_package("res840-spatial-hold", "1", sha)
                    for sha in result["dataset"]["packages"]]
        refusal = next(item for item in packages if item["acquisition_id"].startswith("res840-finger_release"))
        self.assertEqual(refusal["disposition"], "NUMERICAL_NOT_QUALIFIED")
        self.assertTrue(all(not artifact["path"].startswith("TRUTH/") for package in packages
                            for artifact in package["artifacts"]))

    def test_rejects_untrusted_or_nonstatic_summary(self):
        with patch("scripts.publish_res840_lake.revision_tree", return_value=self.source["tree"]):
            with self.assertRaisesRegex(ValueError, "TRUSTED_SUMMARY_DIGEST_MISMATCH"):
                publish(self.lake, self.run, "0" * 64, "1")
        self.summary["cases"][-1]["static_equilibrium"] = "NOT_CERTIFIED"
        self.summary_path.write_bytes(canonical(self.summary))
        with patch("scripts.publish_res840_lake.revision_tree", return_value=self.source["tree"]):
            with self.assertRaisesRegex(ValueError, "REGISTERED_OBSERVATION_MISMATCH"):
                publish(self.lake, self.run, digest(self.summary_path.read_bytes()), "1")

    def test_rejects_identical_replica_tampering_against_trusted_inventory(self):
        target = "SOURCE/nominal_0p3s_red_window/manifest.json"
        for replica in ("a", "b"):
            path = self.run / replica / target
            path.write_bytes(path.read_bytes() + b" ")
        with patch("scripts.publish_res840_lake.revision_tree", return_value=self.source["tree"]):
            with self.assertRaisesRegex(ValueError, "TRUSTED_REPLAY_INVENTORY_MISMATCH"):
                publish(self.lake, self.run, self.summary_sha, "1")


if __name__ == "__main__":
    unittest.main()
