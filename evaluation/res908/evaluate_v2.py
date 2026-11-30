"""RES-908 v2 evaluator: rules digest, cohort pins, admission, observation-domain (A) rows, protected custody and
protected (B) comparisons helpers.

v1 (evaluate.py, references.py) is not modified. v1 helpers are reused only where the v2 rule is unchanged.

Rules and pins are separate. spec-v2.json holds only rules; its digest is spec_rules_sha256 (excludes the
field itself). cohort-pins-v2.json holds the publication pins and is bound to spec_rules_sha256. Phase A and
Phase B both materialize the spec view as rules + pins and run the same admission against the published bundles.
"""

import copy
import gzip
import hashlib
import json
import math
import os
import subprocess
from fractions import Fraction as F
from pathlib import Path

from . import evaluate as E
from . import references as R
from . import references_v2 as V
from . import truth_normalizer as TN
from .consumer_bundles import LakeConsumerResultAdapter

HERE = Path(__file__).resolve().parent
SPEC_V2_PATH = HERE / "spec-v2.json"
HASH_V2_PATH = HERE / "spec-v2.sha256"
PINS_PATH = HERE / "cohort-pins-v2.json"
PINS_SHA_PATH = HERE / "cohort-pins-v2.sha256"
PUBLICATION_LOG_PATH = HERE / "cohort-publication-log-v2.jsonl"
PHASE_ENV = "RES908_PROTECTED_PHASE"
FROZEN_ENV = "RES908_V2_FROZEN_BY_LEAD"
SCHEMA_V2 = "RES908-EVALUATION-SPEC-2.0"
PINS_KIND = "RES908CohortPins"
NORMALIZED_REFERENCE_KIND = "RES908ProtectedReferenceV2"
ROLE_TRUTH_REFERENCE = "truth-reference"
LAKE_ROOT_DEFAULT = "E:/Data/Lake/Biomechanics"
ISOLATION_KEYS = frozenset({"image_id", "docker_argv_sha256", "probe_summary_sha256", "probe_passed",
                            "native_extension_sha256", "projection_id", "projection_policy"})
# Rules revision 2.0.1: projection_id is pinned per case (each package has its own consumer projection);
# projection_policy is a dict and is cohort-shared. Dict values are compared in canonical JSON form.
PIN_FIELDS = ("consumer_revision", "native_build", "image_id", "projection_policy")
CASE_PIN_FIELDS = ("projection_id",)
PLACEHOLDER = "PENDING_PUBLICATION"


def canonical_field(value):
    """Canonical text of a pinned value: strings as given, anything else as sorted compact JSON."""
    if isinstance(value, str):
        return value
    return E.canonical_bytes(value).decode("ascii").rstrip("\n")
# Product code for the slack projection refusal (the producer code is mapped by the correspondence table).
PRODUCT_PROJECTION_CODES = frozenset({V.SLACK_CODE_CORRESPONDENCE["product_code"]})

# Verdict vocabulary. LIMITATION statuses are reported, never counted as PASS, and do not make a case incomplete.
LIMITATION_STATUSES = frozenset({"NOT_APPLICABLE", "MODEL_DOMAIN_MISMATCH_NOT_COMPARED", "NOT_WRITTEN",
                                 "INFORMATIONAL_NOT_CLAIMED"})


class ProtectedReferenceRefused(RuntimeError):
    """The protected custody chain failed: missing index, catalog, object, a link, or a binding mismatch."""


class ProtectedReferenceIncomplete(RuntimeError):
    """A registered reference lacks a field the comparison needs, or its layout is not normalized."""


class AdmissionRefused(RuntimeError):
    """A cohort attempt is superseded, unpinned, or inconsistent with the published bundles."""


class PinsRefused(RuntimeError):
    """cohort-pins-v2.json is absent, not bound to the frozen rules, or does not match its publication log."""


# ------------------------------------------------------------------ rules and pins custody

def rules_digest(obj):
    """Canonical SHA-256 of the spec excluding spec_rules_sha256 itself. Pins are never part of the spec."""
    return hashlib.sha256(E.canonical_bytes({k: v for k, v in obj.items() if k != "spec_rules_sha256"})).hexdigest()


def load_spec_v2(path=SPEC_V2_PATH, hash_path=HASH_V2_PATH):
    """Load the rules spec and check its digest against the field and the committed hash file.

    Returns (spec, file_sha256). file_sha256 is the SHA-256 of the spec file bytes (EvaluationReceipt.specification).
    """
    data = Path(path).read_bytes()
    obj = json.loads(data.decode("utf-8"))
    if obj.get("schema") != SCHEMA_V2:
        raise E.SpecIntegrityError("not a RES908-EVALUATION-SPEC-2.0 document")
    digest = rules_digest(obj)
    if digest != obj.get("spec_rules_sha256"):
        raise E.SpecIntegrityError("spec_rules_sha256 does not match the canonical rules content")
    committed = Path(hash_path).read_text(encoding="ascii").split()[0]
    if committed != digest:
        raise E.SpecIntegrityError("spec-v2.sha256 does not match the rules digest")
    return obj, hashlib.sha256(data).hexdigest()


def load_pins(spec, pins_path=PINS_PATH, sha_path=PINS_SHA_PATH, log_path=PUBLICATION_LOG_PATH):
    """Load and verify the cohort pins. Refuses unless the pins are bound to these frozen rules and the
    committed publication log hashes to the value the pins record."""
    if not Path(pins_path).exists():
        raise PinsRefused("cohort-pins-v2.json is absent: the cohort is not published")
    data = Path(pins_path).read_bytes()
    pins = json.loads(data.decode("utf-8"))
    if pins.get("kind") != PINS_KIND:
        raise PinsRefused("pins kind mismatch")
    if pins.get("spec_rules_sha256") != spec["spec_rules_sha256"]:
        raise PinsRefused("pins are not bound to the frozen rules digest")
    if Path(sha_path).read_text(encoding="ascii").split()[0] != hashlib.sha256(data).hexdigest():
        raise PinsRefused("cohort-pins-v2.sha256 does not match the pins file")
    if not Path(log_path).exists() or hashlib.sha256(Path(log_path).read_bytes()).hexdigest() != pins["publication_log_sha256"]:
        raise PinsRefused("committed publication log does not match the pins")
    return pins


def materialize(spec, pins):
    """In-memory view of the spec with the pins filled in. Used for admission. Nothing is written."""
    view = copy.deepcopy(spec)
    by_key = {c["case_key"]: c for c in pins["cases"]}
    for case in view["cases"]:
        pinned = by_key.get(case["case_key"])
        case["consumer_attempt_id"] = pinned["consumer_attempt_id"] if pinned else PLACEHOLDER + ":" + case["case_key"]
        for field in CASE_PIN_FIELDS:
            case[field] = pinned[field] if pinned else PLACEHOLDER + ":" + case["case_key"]
    for field in PIN_FIELDS:
        view["consumer"][field] = pins["consumer"][field]
    view["consumer"]["pin_status"] = "PINNED_PUBLICATION"
    return view


def pin_problems(spec):
    """Placeholders left in a materialized view. Admission refuses before any bundle is read while any remain."""
    problems = [f"consumer.{f} is a placeholder" for f in PIN_FIELDS
                if canonical_field(spec["consumer"].get(f, "")).startswith("PENDING")]
    problems += [f"{c['case_key']}: {f} is a placeholder" for c in spec["cases"] for f in ("consumer_attempt_id",
                 *CASE_PIN_FIELDS) if str(c.get(f, "")).startswith("PENDING")]
    return problems


# ------------------------------------------------------------------ admission

def load_supersession(lake_root):
    """Map superseded attempt id -> index entry from every SUPERSESSION index (append-only, digest-verified)."""
    root = Path(lake_root) / "results/plate2bar/SUPERSESSION"
    superseded = {}
    for index_path in sorted(root.glob("*.json")):
        index = json.loads(index_path.read_bytes().decode("utf-8"))
        if index.get("kind") != "SupersessionIndex":
            raise AdmissionRefused(f"unexpected supersession index kind in {index_path.name}")
        sha = index["record_sha256"]
        data = (Path(lake_root) / "results/objects/sha256" / sha[:2] / sha).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise AdmissionRefused(f"supersession object digest mismatch in {index_path.name}")
        for entry in json.loads(data.decode("utf-8"))["entries"]:
            superseded[entry["superseded_attempt_id"]] = dict(entry, index=index_path.name)
    return superseded


def admit_cohort(view, records, superseded):
    """Hard gate on a materialized view. records: {case_key: admission record from the published bundle}.

    REFUSED_ADMISSION on placeholders, a superseded attempt, attempt or package mismatch, SOURCE manifest digest
    mismatch, isolation.json absent or incomplete, a native or isolation identity that differs from the pins,
    or a cohort that does not share one head, native build, image, projection id and projection policy.
    """
    reasons = pin_problems(view)
    if reasons:
        return {"status": "REFUSED_ADMISSION", "reasons": reasons, "consumer_revision": None, "native_build": None}
    pins = view["consumer"]
    for case in view["cases"]:
        key = case["case_key"]
        rec = records.get(key)
        if rec is None:
            reasons.append(f"{key}: no final attempt record")
            continue
        if rec["attempt_id"] != case["consumer_attempt_id"]:
            reasons.append(f"{key}: attempt id differs from the pinned publication")
        if rec["package_id"] != case["package_id"]:
            reasons.append(f"{key}: package id differs from the spec")
        if rec["source_manifest_sha256"] != case["source_manifest"]["sha256"]:
            reasons.append(f"{key}: SOURCE manifest sha256 differs from consumption.json original digest")
        if rec["consumer_revision"] != pins["consumer_revision"]:
            reasons.append(f"{key}: consumer revision differs from the pinned publication")
        if rec["native_build"] != pins["native_build"]:
            reasons.append(f"{key}: native build differs from the pinned publication")
        iso = rec.get("isolation")
        if iso is None:
            reasons.append(f"{key}: isolation.json absent")
        elif set(iso) != ISOLATION_KEYS:
            reasons.append(f"{key}: isolation.json keys differ from the required set")
        else:
            if iso["probe_passed"] is not True:
                reasons.append(f"{key}: restriction probe did not pass")
            if any(iso[k] is None for k in ISOLATION_KEYS):
                reasons.append(f"{key}: isolation.json has a null identity field")
            if iso["native_extension_sha256"] != rec["native_build"]:
                reasons.append(f"{key}: isolation native sha differs from the executed native identity")
            if iso["image_id"] != pins["image_id"]:
                reasons.append(f"{key}: isolation image_id differs from the pinned publication")
            if iso["projection_id"] != case["projection_id"]:
                reasons.append(f"{key}: isolation projection_id differs from the pinned case projection")
            if canonical_field(iso["projection_policy"]) != canonical_field(pins["projection_policy"]):
                reasons.append(f"{key}: isolation projection_policy differs from the pinned publication")
        if rec["attempt_id"] in superseded:
            reasons.append(f"{key}: attempt {rec['attempt_id']} is superseded "
                           f"({superseded[rec['attempt_id']]['reason_code']})")
    heads = {r["consumer_revision"] for r in records.values()}
    natives = {r["native_build"] for r in records.values()}
    if len(heads) != 1 or len(natives) != 1:
        reasons.append("cohort does not share one consumer head and native build")
    isos = [r["isolation"] for r in records.values() if r.get("isolation") and set(r["isolation"]) == ISOLATION_KEYS]
    if len({i["image_id"] for i in isos}) > 1:
        reasons.append("isolation image_id differs across the cohort")
    if len({canonical_field(i["projection_policy"]) for i in isos}) > 1:
        reasons.append("isolation projection_policy differs across the cohort")
    # projection_id is per case by construction and is checked against the case pin above, not across the cohort.
    status = "ADMITTED" if not reasons else "REFUSED_ADMISSION"
    return {"status": status, "reasons": reasons, "consumer_revision": pins["consumer_revision"],
            "native_build": pins["native_build"]}


# ------------------------------------------------------------------ adapter

class ConsumerAdapterV2(LakeConsumerResultAdapter):
    """Extraction-only extension of the v1 lake adapter. Copies emitted values; never computes them."""

    def admission_record(self, case_key):
        b = self.bundle(case_key)
        consumption = b.read("consumption.json")
        native = b.read("native.json")
        source_sha = None
        for item in consumption.get("declared_inputs", []):
            if item.get("path") == "SOURCE/manifest.json":
                source_sha = item["original_sha256"]
        isolation = b.read("isolation.json") if b.has("isolation.json") else None
        return {"attempt_id": b.attempt_id, "package_id": b.package, "source_manifest_sha256": source_sha,
                "consumer_revision": consumption["effective_configuration"]["consumer_revision"],
                "native_build": native["native_extension_sha256"], "isolation": isolation}

    def force_statistics(self, case_key):
        """Full-window FORCE statistics copied from force_observation.json.

        Extraction fix (documented in the commit and the report): bundles since 17437d00-successor cohort carry each
        observation under a ``payload`` object (operation, plate, value, window). The frozen v1 extraction read these
        keys at the top level, found no full window, and silently reported NOT_EMITTED for values that were present.
        This reads ``payload`` when present and falls back to the top-level layout. Also maps the bilateral totals
        (OBSERVED_PEAK and OBSERVATION_DOMAIN_INTEGRAL on TOTAL). Values are copied; nothing is computed.
        """
        from .consumer_bundles import _full_window
        b = self.bundle(case_key)
        if not b.has("force_observation.json"):
            return super().force_statistics(case_key)
        fo = b.read("force_observation.json")
        record = fo.get("full_record", fo)
        n = self.sample_counts[case_key]
        if record.get("sample_count") not in (None, n) or record.get("record_sample_count", n) != n:
            raise RuntimeError(f"{case_key}: force_observation sample count differs from SOURCE")
        out = {ch: {"mean": None, "peak": None, "integral": None} for ch in ("left", "right", "total")}
        plate = {"LEFT": "left", "RIGHT": "right", "BOTH": "total", "TOTAL": "total"}
        for r in record["results"]:
            p = r.get("payload", r)
            if not _full_window(p.get("window", r.get("window")), n):
                continue
            ch = plate.get(p.get("plate"))
            if ch is None:
                continue
            op, value = p.get("operation"), p.get("value")
            if op == "SAMPLE_MEAN" and ch != "total":
                out[ch]["mean"] = value
            elif op == "BILATERAL_OBSERVED_SUM" and ch == "total":
                out[ch]["mean"] = value
            elif op == "OBSERVED_PEAK":
                out[ch]["peak"] = value
            elif op == "OBSERVATION_DOMAIN_INTEGRAL":
                out[ch]["integral"] = value
        return out

    def identity_record(self, case_key):
        """observation_identity.json as emitted (the consumer's identity record). NotEmitted when absent."""
        b = self.bundle(case_key)
        if not b.has("observation_identity.json"):
            raise E.NotEmitted("no observation identity record in the bundle")
        return b.read("observation_identity.json")

    def guide_displacement(self, case_key):
        """Guide attachment displacement d_i - d_0 as emitted (guide_attachment_displacement.json payload).
        Returns {sample_index, displacement_m}. NotEmitted when the artifact is absent."""
        b = self.bundle(case_key)
        if not b.has("guide_attachment_displacement.json"):
            raise E.NotEmitted("no guide attachment displacement artifact in the bundle")
        payload = b.read("guide_attachment_displacement.json")["payload"]
        return {"sample_index": payload["sample_index"], "displacement_m": payload["displacement_m"]}

    def clock_components(self, case_key):
        """Receipt components for the two LPT window ends (binary64, consumer upper bounds)."""
        b = self.bundle(case_key)
        if b.has("bounded_clock.json"):
            doc = b.read("bounded_clock.json")
            if doc.get("state") != "IDENTIFIED":
                raise E.NotEmitted("bounded clock receipt not identified")
            receipt = doc["receipt"]
            max_bound = doc["max_bound_s"]
        elif b.has("import.json") and b.read("import.json").get("timing_admission") is not None:
            ta = b.read("import.json")["timing_admission"]
            if ta["outcome"]["state"] != "QUALIFIED":
                raise E.NotEmitted("timing admission not qualified")
            receipt = ta["bounded_clock"]
            max_bound = receipt["max_bound_s"]
        else:
            raise E.NotEmitted("no bounded clock receipt for this case")
        return dict(lo=receipt["components_lpt_window_lo"], hi=receipt["components_lpt_window_hi"],
                    window=receipt["lpt_window_s"], nominal_alpha=receipt["nominal_alpha"],
                    nominal_beta=receipt["nominal_beta"], polygon_vertices=receipt["polygon_vertices"],
                    beta_interval=receipt["beta_interval"], max_bound_s=max_bound)

    def refusal_pairs(self, case_key):
        """(code, scope) pairs from refusal.json, the complete emitted refusal list."""
        b = self.bundle(case_key)
        if not b.has("refusal.json"):
            return []
        return [(r["code"], r.get("scope")) for r in b.read("refusal.json").get("refusals", [])]

    def cable_payload_emitted(self, case_key):
        try:
            payload = self._cable(case_key)
        except E.NotEmitted:
            raise
        return not (isinstance(payload, dict) and "refusal" in payload)

    def cable_refusal_code(self, case_key):
        payload = self._cable(case_key)
        return payload["refusal"] if isinstance(payload, dict) and "refusal" in payload else None


# ------------------------------------------------------------------ SOURCE helpers and A rows

def source_streams(lake_root, case):
    out = {}
    for name, entry in case["source_streams"].items():
        if name in ("force", "lpt", "angle"):
            out[name] = E.load_source_csv(lake_root, entry)
    return out


def source_identity_rows(streams):
    """Recomputed identity of each SOURCE stream (sample_index first/last/count, gaps, binary64 hashes)."""
    rows = {}
    for name, cols in streams.items():
        values = {k: v for k, v in cols.items() if k not in ("sample_index", "time_s", "slack")}
        values = {k: v for k, v in values.items() if all(isinstance(x, float) for x in v)}
        rows[name] = V.sample_identity_record(cols["sample_index"], cols["time_s"], values)
    return rows


def _row(name, status, **extra):
    return dict(quantity=name, status=status, **extra)


def _clock_a_v2(case, adapter, view, expect_no_map, lpt_times):
    key = case["case_key"]
    try:
        got = adapter.clock_components(key)
    except E.NotEmitted as exc:
        if expect_no_map:
            return _row("CLOCK_IDENT_A", "PASS", reason="no coupled map emitted (expected for unbounded jitter)",
                        detail=str(exc))
        return _row("CLOCK_IDENT_A", "NOT_EMITTED", reason=str(exc))
    if expect_no_map:
        return _row("CLOCK_IDENT_A", "FAIL", reason="coupled map emitted where the refusal is expected")
    x_edges = view["devices"]["lpt"]["edge_native_times_s"]
    y_edges = view["devices"]["force"]["edge_native_times_s"]
    ident = R.affine_identification(x_edges, y_edges, view["capture_error_bound_s"])
    if ident["status"] != "ADMITTED":
        return _row("CLOCK_IDENT_A", "FAIL", independent=ident["status"], reason="independent identification refused")
    alpha_n, beta_n = V.clock_nominal_from_endpoints(x_edges, y_edges)
    nominal_exact = (R.parse_rational(got["nominal_alpha"]) == alpha_n
                     and R.parse_rational(got["nominal_beta"]) == beta_n)
    vertices = ident["vertices"]
    consumer_vertices = {(R.parse_rational(b), R.parse_rational(a)) for a, b in got["polygon_vertices"]}
    polygon_exact = consumer_vertices == set(vertices)
    beta_raw = got["beta_interval"]
    betas = [b for _, b in vertices]
    if all(isinstance(v, str) for v in beta_raw):
        beta_form = "rational_num_den"
        beta_ok = tuple(R.parse_rational(v) for v in beta_raw) == (min(betas), max(betas))
    else:
        beta_form = "binary64_outward"
        beta_ok = V.binary64_interval_contains(beta_raw[0], beta_raw[1], min(betas), max(betas))
    lo_t, hi_t = F(got["window"][0]), F(got["window"][1])
    window_in_source = F(min(lpt_times)) <= lo_t and hi_t <= F(max(lpt_times)) and lo_t < hi_t
    checks = {}
    b_total_ends = []
    for end, comp, x in (("lo", got["lo"], lo_t), ("hi", got["hi"], hi_t)):
        exact_fit = V.clock_b_fit(vertices, (alpha_n, beta_n), x)
        checks[f"B_fit_{end}_upper_ok"] = V.binary64_upper_ok(comp["B_fit"], exact_fit)
        parts = [F(comp[k]) for k in ("B_fit", "B_model", "B_sample", "B_num")]
        checks[f"B_total_{end}_covers_parts"] = F(comp["B_total"]) * (1 + 16 * R.U) >= sum(parts)
        b_total_ends.append(comp["B_total"])
    checks["max_bound_is_window_max"] = float(got["max_bound_s"]) == max(b_total_ends)
    ok = nominal_exact and polygon_exact and beta_ok and window_in_source and all(checks.values())
    return _row("CLOCK_IDENT_A", "PASS" if ok else "FAIL", independent="ADMITTED", nominal_exact=nominal_exact,
                polygon_exact=polygon_exact, beta_form=beta_form, beta_interval_contains_exact=beta_ok,
                window_within_source=window_in_source, checks=checks,
                tolerance="nominal and polygon exact; beta binary64 contains exact; B_fit binary64 upper bound within 16u")


def _cable_a_v2(case, adapter, angle, quantum, theta_w):
    key = case["case_key"]
    readings, thetas, slack = angle["encoder_length_m"], angle["inclination_rad"], angle["slack"]
    n = len(readings)
    try:
        emitted = adapter.cable_payload_emitted(key)
    except E.NotEmitted as exc:
        return [_row("CABLE_NOMINAL_CLAMPED_V1_A", "NOT_EMITTED", reason=str(exc)),
                _row("CABLE_INTERVAL_V2_A", "NOT_EMITTED", reason=str(exc))]
    if not emitted:
        code = adapter.cable_refusal_code(key)
        ok = code in PRODUCT_PROJECTION_CODES and any(slack)
        return [_row("CABLE_NO_VERTICAL_ON_REFUSAL_A", "PASS" if ok else "FAIL", code=code,
                     slack_count=sum(slack), n=n)]
    if any(slack):
        return [_row("CABLE_NOMINAL_CLAMPED_V1_A", "FAIL", reason="payload emitted with slack samples present")]
    outside_domain = [i for i, t in enumerate(thetas) if not V.cable_angle_domain(t, theta_w)[1]]
    if outside_domain:
        return [_row("CABLE_NOMINAL_CLAMPED_V1_A", "FAIL", reason="inclination outside the uncertainty domain",
                     first_index=outside_domain[0], count=len(outside_domain))]
    nominal = adapter.cable_nominal(key)
    intervals = adapter.cable_intervals(key)
    exact_nominal = V.cable_nominal_clamped_polar_v1(readings, thetas)
    exact_intervals = V.cable_displacement_interval_v2(readings, thetas, quantum, theta_w)
    outside = clamped = 0
    nominal_ok = True
    worst_nom = F(0)
    contained, widths_c, widths_e, worst_violation = 0, [], [], F(0)
    for i in range(n):
        out_flag, _ = V.cable_angle_domain(thetas[i], theta_w)
        if out_flag:
            outside += 1
            clamped += 1
        tol = R.cable_nominal_tolerance(readings[i], readings[0], exact_nominal[i])
        diff = abs(F(nominal[i]) - exact_nominal[i])
        worst_nom = max(worst_nom, diff - tol)
        nominal_ok &= diff <= tol
        lo_r, hi_r = exact_intervals[i]
        lo_c, hi_c = intervals[i]
        tol_i = V.cable_interval_tolerance_v2(readings[i], readings[0], lo_r, hi_r)
        sound = F(lo_c) <= lo_r + tol_i and F(hi_c) >= hi_r - tol_i
        contained += sound
        widths_c.append(float(hi_c) - float(lo_c))
        widths_e.append(float(hi_r - lo_r))
        worst_violation = max(worst_violation, float(lo_c) - float(lo_r + tol_i), float(hi_r - tol_i) - float(hi_c))
    zero_identity = nominal[0] == 0 and tuple(intervals[0]) == (0.0, 0.0)
    rows = [_row("CABLE_NOMINAL_CLAMPED_V1_A", "PASS" if (nominal_ok and zero_identity) else "FAIL", n=n,
                 clamped_samples=clamped, zero_sample_identity=zero_identity, max_excess_over_tolerance=float(worst_nom),
                 tolerance="4e-15(L_i+L_0) + 4u|dz_ref| per sample, CABLE_NOMINAL_CLAMPED_POLAR_V1")]
    ratios = sorted(widths_c[k] / widths_e[k] for k in range(1, n) if widths_e[k] > 0)
    rows.append(_row("CABLE_INTERVAL_V2_A", "PASS" if contained == n else "FAIL", n=n,
                     sound_fraction=contained / n, max_violation_m=float(worst_violation),
                     width_ratio_min_median_max=[ratios[0], ratios[len(ratios) // 2], ratios[-1]] if ratios else None,
                     tolerance="lo_c <= lo_r + tol and hi_c >= hi_r - tol, tol = 4e-15(L_i+L_0) + 4u max(|lo_r|,|hi_r|)"))
    return rows


def _slack_evidence_row(case, lake_root):
    """DIAGNOSTICS/slack_refusal.json: digest-verified, and it names the product slack refusal code."""
    entry = case.get("slack_refusal_evidence")
    if not entry:
        return None
    try:
        data = E.load_source_bytes(lake_root, entry)
    except E.SpecIntegrityError as exc:
        return _row("SLACK_EVIDENCE_A", "FAIL", reason=str(exc))
    code = V.SLACK_CODE_CORRESPONDENCE["product_code"]
    ok = code.encode() in data
    return _row("SLACK_EVIDENCE_A", "PASS" if ok else "FAIL", digest_verified=True, product_code=code,
                names_product_code=ok)


def _refusal_row(case, adapter):
    """REFUSAL_TABLE_B: emitted (code, scope) pairs equal the spec's explicit expectation table."""
    expected = {tuple(x) for x in case["expected_refusals"]}
    result = V.compare_refusals(adapter.refusal_pairs(case["case_key"]), expected)
    row = _row("REFUSAL_TABLE_B", result["status"], **{k: v for k, v in result.items() if k != "status"})
    if case.get("slack_refusal_evidence"):
        emitted = [c for c, _ in adapter.refusal_pairs(case["case_key"])]
        present = V.SLACK_CODE_CORRESPONDENCE["product_code"] in emitted
        row["slack_correspondence"] = dict(V.SLACK_CODE_CORRESPONDENCE, product_code_emitted=present)
        row["status"] = "PASS" if (present and result["status"] == "PASS") else "FAIL"
    return row


def run_observation_domain_v2(view, lake_root, adapter):
    """Phase A v2 over the full record for a materialized (pinned) view. No protected data is read."""
    problems = pin_problems(view)
    if problems:
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_rules_sha256": view["spec_rules_sha256"],
                "admission": {"status": "REFUSED_ADMISSION", "reasons": problems}, "cases": {}}
    records = {}
    try:
        for case in view["cases"]:
            records[case["case_key"]] = adapter.admission_record(case["case_key"])
    except Exception as exc:  # a bundle that cannot be read is an admission failure, not a guess
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_rules_sha256": view["spec_rules_sha256"],
                "admission": {"status": "REFUSED_ADMISSION", "reasons": [f"bundle unreadable: {exc}"]}, "cases": {}}
    admission = admit_cohort(view, records, load_supersession(lake_root))
    out = {}
    if admission["status"] != "ADMITTED":
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_rules_sha256": view["spec_rules_sha256"],
                "admission": admission, "cases": {}}
    for case in view["cases"]:
        out[case["case_key"]] = case_a_rows(case, lake_root, adapter)
    return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_rules_sha256": view["spec_rules_sha256"],
            "admission": admission, "cases": out}


# Frozen identity rule (new_consumer_outputs item 5; tolerances T_A_IDENTITY_RECORD and T_A_SAMPLE): the consumer's
# observation_identity.json stream record is compared with SOURCE recomputed fields. The FORCE and LPT sample rows
# are the value-column subset of the same comparison (binary64 hashes of time and the sample values).
IDENTITY_STREAMS = {"FORCE": "force", "LPT": "lpt", "ANGLE": "angle"}


def _stream_checks(got, expected):
    """Boolean checks of one consumer stream record against the recomputed SOURCE fields. No values are returned."""
    canon_exp = expected["canonical_binary64_sha256"]
    canon_got = got.get("canonical_binary64_sha256", {})
    return {
        "sample_index_first": got["sample_index"]["first"] == expected["sample_index"]["first"],
        "sample_index_last": got["sample_index"]["last"] == expected["sample_index"]["last"],
        "sample_index_count": got["sample_index"]["count"] == expected["sample_index"]["count"],
        "gaps_missing_count": got["gaps"]["missing_count"] == expected["gaps"]["missing_count"],
        "gaps_monotonic": got["gaps"]["monotonic_increasing"] == expected["gaps"]["monotonic_increasing"],
        "column_set": set(canon_got) == set(canon_exp),
        **{f"hash_{name}": canon_got.get(name) == digest for name, digest in canon_exp.items()},
    }


def identity_rows(case, adapter, streams):
    """OBSERVATION_IDENTITY_A plus FORCE_SAMPLE_IDENTITY_A and LPT_SAMPLE_IDENTITY_A, from the consumer identity record."""
    key = case["case_key"]
    try:
        record = adapter.identity_record(key)
    except E.NotEmitted as exc:
        return [_row("OBSERVATION_IDENTITY_A", "NOT_EMITTED", reason=str(exc)),
                _row("FORCE_SAMPLE_IDENTITY_A", "NOT_EMITTED", reason=str(exc)),
                _row("LPT_SAMPLE_IDENTITY_A", "NOT_EMITTED", reason=str(exc))]
    got_by_stream = {s.get("stream"): s for s in record.get("streams", [])}
    per_stream, verdicts = {}, {}
    for stream, src_key in IDENTITY_STREAMS.items():
        if src_key not in streams:
            continue
        cols = streams[src_key]
        expected = V.recomputed_stream_identity(
            cols["sample_index"], cols["time_s"],
            {k: v for k, v in cols.items() if k not in ("sample_index", "time_s")})
        if stream not in got_by_stream:
            per_stream[stream] = {"record_present": False}
            verdicts[stream] = False
            continue
        checks = _stream_checks(got_by_stream[stream], expected)
        per_stream[stream] = {"record_present": True, "checks": checks}
        verdicts[stream] = all(checks.values())

    def status(ok):
        return "PASS" if ok else "FAIL"

    def stream_passes(stream, keys):
        present = per_stream.get(stream, {}).get("record_present", False)
        return present and all(per_stream[stream]["checks"].get(k, False) for k in keys)

    force_ok = stream_passes("FORCE", ("sample_index_first", "sample_index_last", "sample_index_count",
                                       "hash_time_s", "hash_force_left_N", "hash_force_right_N"))
    lpt_ok = stream_passes("LPT", ("sample_index_first", "sample_index_last", "sample_index_count",
                                   "hash_time_s", "hash_displacement_m"))
    return [
        _row("OBSERVATION_IDENTITY_A", status(all(verdicts.values()) and bool(verdicts)),
             tolerance="T_A_IDENTITY_RECORD", streams=per_stream),
        _row("FORCE_SAMPLE_IDENTITY_A", status(force_ok), tolerance="T_A_SAMPLE",
             basis="FORCE stream identity record: sample indices, time_s and force_left_N/force_right_N binary64 hashes"),
        _row("LPT_SAMPLE_IDENTITY_A", status(lpt_ok), tolerance="T_A_SAMPLE",
             basis="LPT stream identity record: sample indices, time_s and displacement_m binary64 hashes"),
    ]


def guide_attachment_row(case, adapter, lpt):
    """GUIDE_ATTACHMENT_DISPLACEMENT_A: |d_c - (d_src_i - d_src_0)| <= 4u(|d_src_i| + |d_src_0|), by sample index."""
    try:
        got = adapter.guide_displacement(case["case_key"])
    except E.NotEmitted as exc:
        return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "NOT_EMITTED", reason=str(exc))
    position = {s: k for k, s in enumerate(got["sample_index"])}
    d, idx = lpt["displacement_m"], lpt["sample_index"]
    ok = True
    for i, s in enumerate(idx):
        if s not in position:
            ok = False
            break
        dc = F(float(got["displacement_m"][position[s]]))
        if abs(dc - (F(d[i]) - F(d[0]))) > R.guide_attachment_tolerance(d[i], d[0]):
            ok = False
            break
    return _row("GUIDE_ATTACHMENT_DISPLACEMENT_A", "PASS" if ok else "FAIL",
                tolerance="T_A_GUIDE_ATTACHMENT", samples=len(idx))


def case_a_rows(case, lake_root, adapter):
    key, kind = case["case_key"], case["kind"]
    streams = source_streams(lake_root, case)
    view = E.load_capture_device_view(lake_root, case["capture_evidence"])
    rows = [_clock_a_v2(case, adapter, view, expect_no_map=(kind == "PLANAR_CONSTRAINED_GUIDE_JITTER"),
                        lpt_times=streams["lpt"]["time_s"])]
    rows.extend(identity_rows(case, adapter, streams))
    if "force" in streams:
        rows.append(E._compare_force_stats(key, adapter, streams["force"]))
    if kind == "PLANAR_CONSTRAINED_GUIDE":
        rows.append(guide_attachment_row(case, adapter, streams["lpt"]))
    if "angle" in streams:
        manifest = E.load_source_manifest(lake_root, case["source_manifest"])
        quantum, theta_w = E._cable_parameters(manifest)
        rows.extend(_cable_a_v2(case, adapter, streams["angle"], quantum, theta_w))
    rows.append(_refusal_row(case, adapter))
    slack = _slack_evidence_row(case, lake_root)
    if slack is not None:
        rows.append(slack)
    return rows


# ------------------------------------------------------------------ protected custody

def protected_gate(spec, spec_file_sha256, environ=None, expected_sha256=None):
    """Refuse unless the phase flag, the freeze of the RULES digest, and the spec hashes all agree."""
    environ = os.environ if environ is None else environ
    if environ.get(PHASE_ENV) != "1":
        raise E.ProtectedPhaseRefused(f"{PHASE_ENV} must be '1'")
    if expected_sha256 is None or expected_sha256 != spec["spec_rules_sha256"]:
        raise E.ProtectedPhaseRefused("expected rules sha256 does not match the spec")
    if environ.get(FROZEN_ENV) != spec["spec_rules_sha256"]:
        raise E.ProtectedPhaseRefused(f"{FROZEN_ENV} must equal spec_rules_sha256 (lead freeze of the rules)")
    if not spec_file_sha256:
        raise E.ProtectedPhaseRefused("spec file digest missing")
    return {"gate": "PASSED", "spec_rules_sha256": spec["spec_rules_sha256"], "spec_file_sha256": spec_file_sha256}


def _guarded_read(path):
    """Read through the lake's link- and reparse-refusing guard (biosyngen_benchmark.lake.guarded)."""
    from biosyngen_benchmark.lake import guarded
    try:
        return guarded(path).read_bytes()
    except Exception as exc:  # any guard refusal or missing file is a custody refusal
        raise ProtectedReferenceRefused(f"unsafe or missing protected path: {path.name}") from exc


def _object_path(lake_root, zone, sha):
    if len(sha) != 64 or sha != sha.lower():
        raise ProtectedReferenceRefused("invalid object digest")
    return Path(lake_root) / zone / "objects/sha256" / sha[:2] / sha


def _read_verified(path, sha, size, label):
    try:
        data = _guarded_read(path)
    except ProtectedReferenceRefused:
        raise ProtectedReferenceRefused(f"protected object missing or unsafe: {label}")
    if hashlib.sha256(data).hexdigest() != sha or (size is not None and len(data) != size):
        raise ProtectedReferenceRefused(f"protected object digest or size mismatch: {label}")
    return data


def load_protected_reference(lake_root, package_id, kind, expected):
    """Load one package's protected custody through index -> catalog -> objects, with binding checks.

    expected: {case_id, acquisition_id, source_manifest_sha256, generation_receipt_sha256, producer_revision}
    (from the frozen rules and the public lake package declaration). Any mismatch refuses.
    Files are selected by registered role name; every role required for the kind must be present.
    """
    if kind not in TN.ROLES_BY_KIND:
        raise ProtectedReferenceRefused(f"unknown kind {kind}")
    index_path = Path(lake_root) / "protected/references" / f"{package_id}.json"
    try:
        index = json.loads(_guarded_read(index_path).decode("utf-8"))
    except (ValueError, ProtectedReferenceRefused) as exc:
        raise ProtectedReferenceRefused(f"index unavailable or unsafe for {package_id}") from exc
    if index.get("kind") != "ProtectedReferenceIndex" or index.get("package_id") != package_id:
        raise ProtectedReferenceRefused("index kind or package id mismatch")
    catalog_sha = index.get("catalog_sha256")
    cat_bytes = _read_verified(_object_path(lake_root, "protected", catalog_sha), catalog_sha, None, "catalog")
    catalog = json.loads(cat_bytes.decode("utf-8"))
    if catalog.get("kind") != "ProtectedReferenceCatalog" or catalog.get("package_id") != package_id:
        raise ProtectedReferenceRefused("catalog kind or package id mismatch")
    for field in ("case_id", "acquisition_id", "source_manifest_sha256", "generation_receipt_sha256",
                  "producer_revision"):
        if catalog.get(field) != expected[field]:
            raise ProtectedReferenceRefused(f"catalog {field} does not match the frozen case binding")
    files = {}
    for item in catalog["files"]:
        data = _read_verified(_object_path(lake_root, "protected", item["sha256"]), item["sha256"],
                              item["bytes"], item["role"])
        if item["role"] in files:
            raise ProtectedReferenceRefused(f"duplicate catalog role {item['role']}")
        files[item["role"]] = {"name": item["original_relative_path"], "bytes": data, "sha256": item["sha256"],
                               "media_type": item["media_type"]}
    missing = [r for r in TN.ROLES_BY_KIND[kind] if r not in files]
    if missing:
        raise ProtectedReferenceRefused(f"catalog lacks required roles: {missing}")
    return {"catalog_sha256": catalog_sha, "catalog": catalog, "files": files,
            "producer_revision": catalog.get("producer_revision")}


def normalize_writer_document(kind, loaded, source_manifest, case_id):
    """Normalize the verified catalog roles with the versioned truth normalizer (truth_normalizer.py)."""
    try:
        return TN.normalize_reference(kind, loaded["files"], source_manifest, case_id=case_id)
    except TN.NormalizationRefused as exc:
        raise ProtectedReferenceIncomplete(f"{kind}: {exc}") from exc


def normalized_from_document(doc):
    if doc.get("kind") != NORMALIZED_REFERENCE_KIND:
        raise ProtectedReferenceIncomplete("normalized reference kind mismatch")
    for field in ("clocks", "force_true_times_s", "lpt_true_times_s"):
        if field not in doc:
            raise ProtectedReferenceIncomplete(f"normalized reference lacks {field}")
    return doc


def producer_binding_check(source_manifest_bytes):
    """Runtime binding (review item 11). The producer files imported by the evaluator must match the blobs recorded
    at their frozen revisions, after CRLF to LF normalization (the worktree is checked out with CRLF). The numpy and
    scipy versions must match the versions recorded in the public spatial SOURCE manifest."""
    import numpy
    import scipy
    manifest = json.loads(source_manifest_bytes.decode("utf-8"))
    world = manifest.get("world") or {}
    if world and (world.get("numpy") != numpy.__version__ or world.get("scipy") != scipy.__version__):
        return {"status": "REFUSED", "reason": "numpy or scipy version differs from the SOURCE record"}
    repo = HERE.parents[1]
    for rev, files in PRODUCER_BINDING.items():
        for rel, digest in files.items():
            data = (repo / rel).read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(data).hexdigest() != digest:
                return {"status": "REFUSED", "reason": f"producer file {rel} differs from {rev}"}
    return {"status": "BOUND", "revisions": sorted(PRODUCER_BINDING), "files": sum(len(f) for f in PRODUCER_BINDING.values())}


PRODUCER_BINDING = {
    "2553b36f38bad7307d429d58950b7c6ee61a3afc": {
        "biosyngen/spatial/force_acquisition.py": "c06f69ad61bed0a458b50f3a87595816c7b8d548fc0ff76d101e287e61fb8b1e",
        "biosyngen/i1/instruments.py": "9b9facee8dce04424124f936e33ba05cfb539b883e5cbbde7e728c4b4946d891",
        "biosyngen/spatial/cable_observation.py": "13be1113947dae75bd1862c2c576cdb37f888371a578546606b524879ae64308",
        "biosyngen/spatial/plate_observation.py": "e78876b1fbafcab2850c1689611e2eef7d13a3b4174448db8e287c9d9c482451",
        "scripts/export_spatial_hold_observations.py": "3f7ed4f8a321f01325b0a4084b7b8b04e3f7ade5eeb7a39f58fd9421156ca972",
    },
    "9732c84e1737e5e52ec436799a31c439324770e0": {
        "biosyngen/i2/paired_export.py": "e96fc5ffc07b460778dd0ae0df37f31071a0ee0a405f94d24c83da73d426aeae",
        "biosyngen/i2/cable_geometry.py": "9cc24f12c06735e774ae69e2fbe5687b4faa510c262e3bc0df8a5382e3592a10",
        "biosyngen/i1/instruments.py": "9b9facee8dce04424124f936e33ba05cfb539b883e5cbbde7e728c4b4946d891",
    },
}


# ------------------------------------------------------------------ Phase B comparisons

def clock_containment_b(consumer_nominal_text, b_total, lpt_window_native_s, clocks):
    alpha_c = R.parse_rational(consumer_nominal_text["nominal_alpha"])
    beta_c = R.parse_rational(consumer_nominal_text["nominal_beta"])
    if len(set(lpt_window_native_s)) < 2:
        return {"status": "NOT_EMITTED", "reason": "fewer than two LPT samples in the declared window"}
    res = R.relative_map_check(alpha_c, beta_c, F(b_total), lpt_window_native_s, clocks["lpt"], clocks["force"])
    return dict(status="PASS" if res["pass"] else "FAIL", max_error_s=float(res["max_error_s"]),
                B_total_s=float(res["B_total_s"]), margin_s=float(res["margin_s"]), points=res["points"],
                statistical=False)


def _trapz(times, values):
    total = 0.0
    for k in range(len(times) - 1):
        total += (times[k + 1] - times[k]) * (values[k] + values[k + 1]) / 2
    return total


def force_stats_b(consumer_stats, ref_force, native_times, sigma_n, step):
    """Statistical FORCE comparison over the full record (per plate and total) against the model reference.

    ref_force: {'left': [...], 'right': [...]} model values at the protected instants of the same samples.
    sigma_n: {'left': sd, 'right': sd}. Family-wise thresholds from references_v2 (Z_FAMILY and the peak union bound).
    """
    n = len(ref_force["left"])
    if n < 1:
        return {"status": "NOT_EMITTED", "reason": "no samples"}
    left, right = [float(x) for x in ref_force["left"]], [float(x) for x in ref_force["right"]]
    weights = V.trapezoid_weights(native_times)
    series = {"left": left, "right": right, "total": [a + b for a, b in zip(left, right)]}
    out = {}
    for name, values in series.items():
        if name == "total":
            sigma, step_eff = math.sqrt(float(sigma_n["left"]) ** 2 + float(sigma_n["right"]) ** 2), 2 * step
        else:
            sigma, step_eff = float(sigma_n[name]), step
        refs = {"mean": sum(values) / n, "peak": max(abs(v) for v in values), "integral": _trapz(native_times, values)}
        thresholds = {"mean": V.force_mean_threshold(sigma, n, step_eff),
                      "peak": V.force_peak_threshold(sigma, n, step_eff),
                      "integral": V.force_integral_threshold(sigma, weights, step_eff)}
        cons = consumer_stats.get(name, {}) if consumer_stats else {}
        metrics = {}
        for metric in ("mean", "peak", "integral"):
            value = cons.get(metric)
            if value is None:
                metrics[metric] = dict(status="NOT_EMITTED", threshold=thresholds[metric])
                continue
            diff = abs(float(value) - refs[metric])
            metrics[metric] = dict(status="PASS" if diff <= thresholds[metric] else "FAIL", consumer=float(value),
                                   reference=refs[metric], abs_diff=diff, threshold=thresholds[metric],
                                   statistical=True, allowance_N=float(V.FORCE_MODEL_DISCREPANCY_ALLOWANCE_N))
        out[name] = metrics
    return out


def cable_containment_b(intervals, true_dz, window=None):
    """Per-sample containment of the true vertical displacement in the consumer interval (binary, no inflation)."""
    idx = list(range(len(intervals))) if window is None else list(window)
    if not idx:
        return {"status": "NOT_EMITTED", "n": 0, "reason": "empty window"}
    contained, worst, widths = 0, 0.0, []
    for k in idx:
        lo, hi = intervals[k]
        z = float(true_dz[k])
        viol = max(float(lo) - z, z - float(hi), 0.0)
        worst = max(worst, viol)
        contained += viol == 0.0
        widths.append(float(hi) - float(lo))
    widths.sort()
    count = len(idx)
    return dict(status="PASS" if contained == count else "FAIL", n=count, containment_fraction=contained / count,
                max_violation_m=worst, width_min_median_max_m=[widths[0], widths[len(widths) // 2], widths[-1]],
                statistical=False, allowance_m=0.0)


def event_brackets_b(brackets):
    if brackets is None:
        return dict(status="NOT_EMITTED")
    return dict(status="NOT_EMITTED", reason="bracket units are undeclared; comparison not defined")


# ------------------------------------------------------------------ verdicts

def flatten_statuses(rows):
    """(name, status) pairs for the verdict. FORCE statistics are flattened per channel and metric."""
    out = []
    for row in rows:
        if "detail" in row and isinstance(row["detail"], dict) and row["quantity"] == "FORCE_STATS_A":
            for name, d in row["detail"].items():
                st = "PASS" if d.get("ok") else ("FAIL" if "ok" in d else d.get("status", "NOT_EMITTED"))
                out.append((f"FORCE_STATS_A.{name}", st))
        elif isinstance(row, dict) and "status" in row:
            out.append((row.get("quantity", "?"), row["status"]))
        elif isinstance(row, dict):
            for key, value in row.items():
                if isinstance(value, dict) and "status" in value:
                    out.append((key, value["status"]))
                elif isinstance(value, dict) and "result" in value:
                    for ch, metrics in value["result"].items():
                        for m, d in metrics.items():
                            out.append((f"{key}.{ch}.{m}", d["status"]))
    return out


def case_verdict(named):
    """PASS only if every applicable row passed. FAIL if any applicable row failed. Otherwise INCOMPLETE.
    Limitation statuses are listed, not counted."""
    applicable = [(n, s) for n, s in named if s not in LIMITATION_STATUSES]
    limitations = sorted({f"{n}:{s}" for n, s in named if s in LIMITATION_STATUSES})
    if any(s == "FAIL" for _, s in applicable):
        verdict = "FAIL"
    elif applicable and all(s == "PASS" for _, s in applicable):
        verdict = "PASS"
    else:
        verdict = "INCOMPLETE"
    return {"verdict": verdict, "applicable_rows": len(applicable),
            "not_pass": sorted({f"{n}:{s}" for n, s in applicable if s != "PASS"}), "limitations": limitations}


def build_execution_receipt(*, case_key, attempt_id, bundle_sha256, spec_rules_sha256, spec_file_sha256,
                            catalog_sha256, evaluator_commit, started_utc, finished_utc, outcomes_sha256):
    return {"case_key": case_key, "consumer_attempt_id": attempt_id, "result_bundle_sha256": bundle_sha256,
            "spec_rules_sha256": spec_rules_sha256, "spec_file_sha256": spec_file_sha256,
            "protected_reference_catalog_sha256": catalog_sha256, "evaluator_commit": evaluator_commit,
            "started_utc": started_utc, "finished_utc": finished_utc, "outcomes_sha256": outcomes_sha256}


def build_evaluation_receipt(*, execution_id, spec_file_sha256, result_bundle_sha256, catalog_sha256,
                             outcomes_bytes, disposition):
    """EvaluationReceipt per docs/lake exchange-v1: specification and outcomes are file-byte digests."""
    return {"kind": "EvaluationReceipt", "schema_version": "1.0", "execution_id": execution_id,
            "specification": spec_file_sha256, "result_bundle": result_bundle_sha256,
            "protected_reference": catalog_sha256, "outcomes": hashlib.sha256(outcomes_bytes).hexdigest(),
            "disposition": disposition}


def publish_evaluation_cli(lake_root, attempt_id, receipt_path, spec_path, outcomes_path, bsg_root, python):
    proc = subprocess.run([python, "-m", "scripts.biomechanics_lake", "--root", str(lake_root),
                           "publish-evaluation", attempt_id, str(receipt_path), str(spec_path), str(outcomes_path)],
                          cwd=bsg_root, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"publish-evaluation failed: {proc.stderr[-400:]}")
    return proc.stdout


def result_publication_manifest(lake_root, attempt_id):
    """result_bundle for EvaluationReceipt: the manifest digest recorded by the result PublicationReceipt."""
    receipt = json.loads(_guarded_read(Path(lake_root) / "results/plate2bar" / f"{attempt_id}.json").decode("utf-8"))
    if receipt.get("kind") != "PublicationReceipt" or receipt.get("publication_id") != attempt_id:
        raise RuntimeError("result publication receipt mismatch")
    return receipt["manifest"]


def _read_stored(lake_root, sha):
    try:
        return _object_path(lake_root, "protected", sha).read_bytes()
    except OSError as exc:
        raise RuntimeError(f"protected object missing: {sha}") from exc


def readback_evaluation(lake_root, execution_id, receipt_bytes, spec_bytes, outcomes_bytes):
    """Read the published evaluation objects back from the protected store and compare bytes."""
    pub_path = Path(lake_root) / "evaluations/protected" / f"{execution_id}.json"
    pub = json.loads(pub_path.read_bytes().decode("utf-8"))
    if pub.get("publication_id") != execution_id or pub.get("zone") != "evaluations-protected":
        raise RuntimeError("evaluation publication receipt mismatch")
    if _read_stored(lake_root, pub["manifest"]) != receipt_bytes:
        raise RuntimeError("stored EvaluationReceipt bytes differ")
    checks = {"evaluation": True}
    for name, data in (("specification", spec_bytes), ("outcomes", outcomes_bytes)):
        sha = hashlib.sha256(data).hexdigest()
        if _read_stored(lake_root, sha) != data:
            raise RuntimeError(f"stored {name} bytes differ")
        checks[name] = True
    return {"status": "READBACK_VERIFIED", "checks": checks, "manifest_sha256": pub["manifest"]}
