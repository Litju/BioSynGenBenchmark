"""Extraction-only ConsumerResultAdapter for plate2bar result bundles (RES-908).

Reads finalized result bundles through the lake command `get-result`, verifies every artifact
against its pinned bytes and SHA-256, and returns the emitted values in the adapter's shape.
Nothing here computes a consumer-side quantity: values are copied from the bundle, and an
absent output raises NotEmitted. Protected TRUTH is never opened here.
"""

import json
import os
import subprocess
from pathlib import Path

from .evaluate import ConsumerResultAdapter, NotEmitted

LAKE_ROOT = "E:/Data/Lake/Biomechanics"
BSG_ROOT = "E:/Data/Projects/BioSynGenBenchmark"
PYTHON = "E:/Data/Projects/BioSynGenBenchmark/.venv/Scripts/python.exe"
OBJECT_ROOT = os.path.join(LAKE_ROOT, "results/objects/sha256")

# Typed out-of-scope refusals. Mechanics and power are judged by the ANALYTICAL_MECHANICS row.
TYPED_SCOPE_CODES = frozenset({"SCOPE_NOT_ADMITTED", "MECHANICAL_OBSERVABILITY_INSUFFICIENT"})


class ConsumerBundle:
    """One finalized result bundle, with artifacts read and hash-verified on demand."""

    def __init__(self, attempt_id):
        self.attempt_id = attempt_id
        proc = subprocess.run([PYTHON, "-m", "scripts.biomechanics_lake", "--root", LAKE_ROOT,
                               "get-result", attempt_id], cwd=BSG_ROOT, capture_output=True,
                              text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        if proc.returncode != 0:
            raise RuntimeError(f"get-result failed for {attempt_id}: {proc.stderr[-400:]}")
        self.manifest = json.loads(proc.stdout)
        self.package = self.manifest["package"]
        self.roles = {a["path"]: a for a in self.manifest["artifacts"]}
        self._cache = {}

    def has(self, path):
        return path in self.roles

    def read(self, path):
        if path in self._cache:
            return self._cache[path]
        entry = self.roles[path]
        data = Path(OBJECT_ROOT, entry["sha256"][:2], entry["sha256"]).read_bytes()
        import hashlib
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise RuntimeError(f"artifact bytes or digest mismatch: {attempt_path(self, path)}")
        doc = json.loads(data.decode("utf-8"))
        self._cache[path] = doc
        return doc


def attempt_path(bundle, path):
    return f"{bundle.attempt_id}:{path}"


def _full_window(window, n):
    return window is not None and list(window) == [0, n - 1]


class LakeConsumerResultAdapter(ConsumerResultAdapter):
    """Maps case keys to finalized attempts and extracts the emitted values."""

    def __init__(self, case_to_attempt, sample_counts):
        self.case_to_attempt = dict(case_to_attempt)
        self.sample_counts = dict(sample_counts)
        self._bundles = {}

    def bundle(self, case_key):
        attempt = self.case_to_attempt[case_key]
        if attempt not in self._bundles:
            self._bundles[attempt] = ConsumerBundle(attempt)
        return self._bundles[attempt]

    # ----------------------------------------------------------- binding
    def final_attempt_records(self):
        records = []
        for case_key in self.case_to_attempt:
            b = self.bundle(case_key)
            consumption = b.read("consumption.json")
            native = b.read("native.json")
            records.append({
                "package_id": b.package,
                "attempt_id": b.attempt_id,
                "consumer_revision": consumption["effective_configuration"]["consumer_revision"],
                "native_build": native["native_extension_sha256"],
            })
        return records

    # ----------------------------------------------------------- samples
    def force_samples(self, case_key):
        raise NotEmitted("no sample-level force arrays are emitted by any result artifact")

    def lpt_samples(self, case_key):
        raise NotEmitted("no LPT displacement arrays are emitted by any result artifact")

    # ----------------------------------------------------------- force statistics
    def force_statistics(self, case_key):
        """Left/right/total mean, peak and integral from emitted results, only for full-window statistics."""
        b = self.bundle(case_key)
        n = self.sample_counts[case_key]
        out = {ch: {"mean": None, "peak": None, "integral": None} for ch in ("left", "right", "total")}
        plate = {"LEFT": "left", "RIGHT": "right", "BOTH": "total"}
        if b.has("force_observation.json"):
            fo = b.read("force_observation.json")
            record = fo.get("full_record", fo)
            if record.get("sample_count") not in (None, n) or record.get("record_sample_count", n) != n:
                raise RuntimeError(f"{case_key}: force_observation sample count differs from SOURCE")
            for r in record["results"]:
                if not _full_window(r.get("window"), n):
                    continue
                ch = plate.get(r.get("plate"))
                if ch is None:
                    continue
                if r["operation"] == "SAMPLE_MEAN" and ch != "total":
                    out[ch]["mean"] = r["value"]
                elif r["operation"] == "BILATERAL_OBSERVED_SUM" and ch == "total":
                    out[ch]["mean"] = r["value"]
                elif r["operation"] == "OBSERVED_PEAK" and ch != "total":
                    out[ch]["peak"] = r["value"]
                elif r["operation"] == "OBSERVATION_DOMAIN_INTEGRAL" and ch != "total":
                    out[ch]["integral"] = r["value"]
            return out
        if b.has("analysis.json"):
            analysis = b.read("analysis.json")["analysis"]
            quantity = {"FZ_LEFT": "left", "FZ_RIGHT": "right"}
            for run in analysis["results"]:
                for r in run.get("results", []):
                    # Only statistics over the full record (start 0, end n-1, exclusive stop n) are extracted.
                    if r.get("start_index") != 0 or r.get("end_index") != n - 1 or r.get("selection_stop_index") != n:
                        continue
                    stat, qid = r.get("statistic_id"), r.get("quantity_id")
                    if stat == "INTERVAL_ARITHMETIC_SAMPLE_MEAN_V1" and qid in quantity:
                        out[quantity[qid]]["mean"] = r["value"]
                    elif stat == "INTERVAL_MAX_V1" and qid in quantity:
                        out[quantity[qid]]["peak"] = r["value"]
                # FORCE_SUM_DIFFERENCE_V1 (statistic 'F_plate,total', end_index 0, value None) is not mapped:
                # its statistic is not documented as a mean, so the total mean stays NOT_EMITTED.
            return out
        raise NotEmitted("no force statistics artifact")

    # ----------------------------------------------------------- clock
    def clock_identification(self, case_key):
        b = self.bundle(case_key)
        if b.has("bounded_clock.json"):
            bc = b.read("bounded_clock.json")
            receipt = bc["receipt"]
            status = "ADMITTED" if bc["state"] == "IDENTIFIED" else bc["state"]
            return dict(status=status, polygon_vertices=receipt["polygon_vertices"],
                        beta_interval=receipt["beta_interval"], B_total_s=bc["max_bound_s"],
                        nominal_alpha=receipt["nominal_alpha"], nominal_beta=receipt["nominal_beta"],
                        source="bounded_clock.json", receipt_sha256=bc["receipt_sha256"])
        if b.has("import.json"):
            ta = b.read("import.json").get("timing_admission")
            if ta is not None:
                outcome = ta["outcome"]
                if outcome["state"] == "REFUSED":
                    return dict(status="REFUSED", code=outcome.get("code"), source="import.json")
                if outcome["state"] == "QUALIFIED":
                    bc = ta["bounded_clock"]
                    return dict(status="ADMITTED", polygon_vertices=bc["polygon_vertices"],
                                beta_interval=bc["beta_interval"], B_total_s=bc["max_bound_s"],
                                nominal_alpha=bc["nominal_alpha"], nominal_beta=bc["nominal_beta"],
                                source="import.json:timing_admission", receipt_sha256=bc["receipt_sha256"])
        raise NotEmitted("no clock receipt or timing refusal emitted for this case")

    # ----------------------------------------------------------- cable
    def _cable(self, case_key):
        b = self.bundle(case_key)
        if b.has("cable_projection.json"):
            cp = b.read("cable_projection.json")
            if cp["state"] == "REFUSED":
                return {"refusal": cp["code"]}
            return cp["payload"]
        if b.has("import.json"):
            adm = b.read("import.json").get("cable_angle_admission")
            if adm and adm.get("state") == "REFUSED":
                return {"refusal": adm["code"]}
        raise NotEmitted("no cable projection emitted for this case")

    def cable_nominal(self, case_key):
        payload = self._cable(case_key)
        if isinstance(payload, dict) and "refusal" in payload:
            return payload
        return payload["nominal_m"]

    def cable_intervals(self, case_key):
        payload = self._cable(case_key)
        if isinstance(payload, dict) and "refusal" in payload:
            return payload
        return list(zip(payload["lower_m"], payload["upper_m"]))

    # ----------------------------------------------------------- refusals and events
    def refusal_codes(self, case_key):
        """Typed refusals with their source artifact, copied from the bundle."""
        b = self.bundle(case_key)
        out = []
        if b.has("refusal.json"):
            for r in b.read("refusal.json").get("refusals", []):
                out.append(dict(code=r["code"], scope=r.get("scope"), source="refusal.json"))
        if b.has("cable_projection.json"):
            cp = b.read("cable_projection.json")
            if cp["state"] == "REFUSED":
                out.append(dict(code=cp["code"], scope="cable", source="cable_projection.json"))
        if b.has("import.json"):
            imp = b.read("import.json")
            ta = imp.get("timing_admission")
            if ta and ta["outcome"]["state"] == "REFUSED":
                out.append(dict(code=ta["outcome"]["code"], scope="clock", source="import.json"))
            adm = imp.get("cable_angle_admission")
            if adm and adm.get("state") == "REFUSED":
                out.append(dict(code=adm["code"], scope="cable", source="import.json"))
        if b.has("analysis.json"):
            product = b.read("analysis.json").get("product")
            if product and product.get("failure_code"):
                out.append(dict(code=product["failure_code"], scope="analysis_product",
                                source="analysis.json:product"))
        return out

    def event_brackets(self, case_key):
        """Emitted event brackets. No result artifact carries event or bracket keys (checked), so None."""
        b = self.bundle(case_key)
        for path in ("analysis.json", "import.json", "reopen.json", "lineage.json"):
            if b.has(path) and _has_key(b.read(path), ("events", "brackets", "event_brackets")):
                raise RuntimeError(f"{case_key}: event bracket keys found in {path}; extraction not implemented")
        return None


def _has_key(x, names):
    if isinstance(x, dict):
        return any(k in names for k in x) or any(_has_key(v, names) for v in x.values())
    if isinstance(x, list):
        return any(_has_key(v, names) for v in x)
    return False
