"""RES-908 v2 evaluator: admission, observation-domain (A) rows, and protected (B) comparisons.

v1 (evaluate.py, references.py) is not modified. Shared v1 helpers are reused only where the
v2 rule is unchanged (force statistics tolerances, force sample/LPT identity, guide attachment).

Phase A reads only public SOURCE observations, public result bundles, and the public supersession
index. Phase B is refused unless RES908_PROTECTED_PHASE=1, the v2 spec hash matches the committed
hash file, and RES908_V2_FROZEN_BY_LEAD equals the spec hash. Phase B loads protected references ONLY
through the ProtectedReferenceIndex -> ProtectedReferenceCatalog -> objects chain with hash checks.
"""

import csv
import gzip
import hashlib
import io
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
PHASE_ENV = "RES908_PROTECTED_PHASE"
FROZEN_ENV = "RES908_V2_FROZEN_BY_LEAD"
SCHEMA_V2 = "RES908-EVALUATION-SPEC-2.0"
NORMALIZED_REFERENCE_KIND = "RES908ProtectedReferenceV2"
# Registered catalog roles (steward registration). Selection is by role name only.
ROLE_TRUTH_REFERENCE = "truth-reference"
ROLES_BY_KIND = {
    "PLANAR_CONSTRAINED_GUIDE": ("truth-checksums", "truth-reference", "truth-support-intervals"),
    "PLANAR_CONSTRAINED_GUIDE_JITTER": ("truth-checksums", "truth-reference", "truth-support-intervals"),
    "PLANAR_CABLE_TAUT": ("truth-checksums", "truth-context-qualification", "truth-mechanics-submission",
                          "truth-model-events", "truth-reference", "truth-support-intervals"),
    "PLANAR_CABLE_SLACK": ("truth-checksums", "truth-context-qualification", "truth-mechanics-submission",
                           "truth-model-events", "truth-reference", "truth-support-intervals"),
    "SPATIAL_HOLD": ("truth-reference", "truth-checksums"),
    "SPATIAL_RELEASE": ("truth-reference", "truth-checksums"),
}
LAKE_ROOT_DEFAULT = "E:/Data/Lake/Biomechanics"


# Product codes for the projection geometry refusals (producer code mapped by the correspondence table).
PRODUCT_PROJECTION_CODES = frozenset({V.SLACK_CODE_CORRESPONDENCE["product_code"], "LPT_CABLE_GEOMETRY_UNSUPPORTED"})


class ProtectedReferenceRefused(RuntimeError):
    """The protected custody chain failed: missing index, catalog, object, or hash mismatch."""


class ProtectedReferenceIncomplete(RuntimeError):
    """A registered reference lacks a normalized field the protected comparison needs."""


class AdmissionRefused(RuntimeError):
    """A cohort attempt is superseded, unpinned, or inconsistent with the spec identity."""


# ------------------------------------------------------------- spec custody

def load_spec_v2(path=SPEC_V2_PATH, hash_path=HASH_V2_PATH):
    """Load the v2 spec, check its canonical hash against the in-file field and the committed hash file.

    Returns (spec, file_sha256). file_sha256 is the SHA-256 of the spec file bytes, which is the
    value bound as EvaluationReceipt.specification (the lake hashes file bytes, not the canonical form).
    """
    data = Path(path).read_bytes()
    obj = json.loads(data.decode("utf-8"))
    if obj.get("schema") != SCHEMA_V2:
        raise E.SpecIntegrityError("not a RES908-EVALUATION-SPEC-2.0 document")
    digest = E.spec_digest(obj)
    if digest != obj.get("spec_sha256"):
        raise E.SpecIntegrityError("spec_sha256 does not match canonical spec content")
    committed = Path(hash_path).read_text(encoding="ascii").split()[0]
    if committed != digest:
        raise E.SpecIntegrityError("spec-v2.sha256 does not match the spec")
    return obj, hashlib.sha256(data).hexdigest()


# ------------------------------------------------------- admission gate

def load_supersession(lake_root):
    """Map superseded attempt id -> index entry, from every lake SUPERSESSION index (append-only).

    Each index file names an object (results/objects/sha256/<hh>/<sha>) whose bytes are verified
    against the sha in its path before parsing.
    """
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


def pin_problems(spec):
    """Placeholders left in the spec. Admission refuses before any bundle is read while any remain."""
    problems = [f"consumer.{f} is a placeholder" for f in ("consumer_revision", "native_build", "image_id",
                                                          "projection_id", "projection_policy")
                if str(spec["consumer"].get(f, "")).startswith("PENDING")]
    problems += [f"{c['case_key']}: consumer_attempt_id is a placeholder" for c in spec["cases"]
                 if c["consumer_attempt_id"].startswith("PENDING")]
    return problems


def admit_cohort(spec, records, superseded):
    """Hard gate (item 7). records: {case_key: dict(attempt_id, package_id, source_manifest_sha256,
    consumer_revision, native_build)} for the final attempt of each case.

    REFUSED_ADMISSION if any attempt is superseded, the attempt or package id differs from the pinned
    spec, the SOURCE manifest digest differs, or the cohort does not share one consumer head and native build.
    """
    reasons = pin_problems(spec)
    if reasons:
        return {"status": "REFUSED_ADMISSION", "reasons": reasons, "consumer_revision": None, "native_build": None}
    pins = spec["consumer"]
    for case in spec["cases"]:
        key = case["case_key"]
        rec = records.get(key)
        if rec is None:
            reasons.append(f"{key}: no final attempt record")
            continue
        if rec["attempt_id"] != case["consumer_attempt_id"]:
            reasons.append(f"{key}: attempt id differs from the pinned spec")
        if rec["package_id"] != case["package_id"]:
            reasons.append(f"{key}: package id differs from the pinned spec")
        if rec["source_manifest_sha256"] != case["source_manifest"]["sha256"]:
            reasons.append(f"{key}: SOURCE manifest sha256 differs from consumption.json original digest")
        iso = rec.get("isolation")
        if rec["consumer_revision"] != pins["consumer_revision"]:
            reasons.append(f"{key}: consumer revision differs from the pinned publication")
        if rec["native_build"] != pins["native_build"]:
            reasons.append(f"{key}: native build differs from the pinned publication")
        iso = rec.get("isolation")
        if iso is not None and set(iso) == ISOLATION_KEYS:
            for field in ("image_id", "projection_id", "projection_policy"):
                if iso[field] != pins[field]:
                    reasons.append(f"{key}: isolation {field} differs from the pinned publication")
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
        if rec["attempt_id"] in superseded:
            reasons.append(f"{key}: attempt {rec['attempt_id']} is superseded ({superseded[rec['attempt_id']]['reason_code']})")
    heads = {r["consumer_revision"] for r in records.values()}
    natives = {r["native_build"] for r in records.values()}
    if len(heads) != 1 or len(natives) != 1:
        reasons.append("cohort does not share one consumer head and native build")
    isos = [r["isolation"] for r in records.values()
            if r.get("isolation") and set(r["isolation"]) == ISOLATION_KEYS]
    for field in ("image_id", "projection_id", "projection_policy"):
        if len({i[field] for i in isos}) > 1:
            reasons.append(f"isolation {field} differs across the cohort")
    status = "ADMITTED" if not reasons else "REFUSED_ADMISSION"
    return {"status": status, "reasons": reasons,
            "consumer_revision": heads.pop() if len(heads) == 1 else None,
            "native_build": natives.pop() if len(natives) == 1 else None}


# ------------------------------------------------------------- adapter v2

ISOLATION_KEYS = frozenset({"image_id", "docker_argv_sha256", "probe_summary_sha256", "probe_passed",
                            "native_extension_sha256", "projection_id", "projection_policy"})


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
        """True when a vertical payload (nominal or intervals) is emitted; False for a typed refusal."""
        payload = self._cable(case_key)
        return not (isinstance(payload, dict) and "refusal" in payload)

    def cable_refusal_code(self, case_key):
        payload = self._cable(case_key)
        return payload["refusal"] if isinstance(payload, dict) and "refusal" in payload else None


# ------------------------------------------------------- SOURCE helpers (A)

def source_streams(lake_root, case):
    """Parsed SOURCE CSV streams declared by the case (force, lpt, angle), verified by digest."""
    out = {}
    for name, entry in case["source_streams"].items():
        if name in ("force", "lpt", "angle"):
            out[name] = E.load_source_csv(lake_root, entry)
    return out


def source_identity_rows(streams):
    """Recomputed identity of each SOURCE stream. Consumer identity records are compared when emitted."""
    rows = {}
    for name, cols in streams.items():
        values = {k: v for k, v in cols.items() if k not in ("sample_index", "time_s", "slack")}
        values = {k: v for k, v in values.items() if all(isinstance(x, float) for x in v)}
        rows[name] = V.sample_identity_record(cols["sample_index"], cols["time_s"], values)
    return rows


def _manifest_clock_edges(view, device):
    return view["devices"][device]["edge_native_times_s"]


# ---------------------------------------------------------- rows (A)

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
    x_edges = _manifest_clock_edges(view, "lpt")
    y_edges = _manifest_clock_edges(view, "force")
    ident = R.affine_identification(x_edges, y_edges, view["capture_error_bound_s"])
    if ident["status"] != "ADMITTED":
        return _row("CLOCK_IDENT_A", "FAIL", independent=ident["status"], reason="independent identification refused")
    alpha_n, beta_n = V.clock_nominal_from_endpoints(x_edges, y_edges)
    nominal_exact = (R.parse_rational(got["nominal_alpha"]) == alpha_n
                     and R.parse_rational(got["nominal_beta"]) == beta_n)
    vertices = ident["vertices"]  # (alpha, beta) exact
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
    ok = (nominal_exact and polygon_exact and beta_ok and window_in_source and all(checks.values()))
    return _row("CLOCK_IDENT_A", "PASS" if ok else "FAIL", independent="ADMITTED", nominal_exact=nominal_exact,
                polygon_exact=polygon_exact, beta_form=beta_form, beta_interval_contains_exact=beta_ok,
                window_within_source=window_in_source, checks=checks,
                tolerance="nominal and polygon exact; beta binary64 contains exact; B_fit binary64 upper bound within 16u")


def _cable_a_v2(case, adapter, angle, quantum, theta_w):
    key = case["case_key"]
    readings, thetas, slack = angle["encoder_length_m"], angle["inclination_rad"], angle["slack"]
    n = len(readings)
    rows = []
    if not adapter.cable_payload_emitted(key):
        code = adapter.cable_refusal_code(key)
        rows.append(_row("CABLE_NO_VERTICAL_ON_REFUSAL_A",
                         "PASS" if (code in PRODUCT_PROJECTION_CODES and any(slack)) else "FAIL",
                         code=code, slack_count=sum(slack), n=n))
        return rows
    nominal = adapter.cable_nominal(key)
    intervals = adapter.cable_intervals(key)
    if any(slack):
        rows.append(_row("CABLE_NOMINAL_CLAMPED_V1_A", "FAIL", reason="payload emitted with slack samples present"))
        return rows
    outside = clamped = 0
    domain_ok = True
    worst_nom = F(0)
    nominal_ok = True
    exact_nominal = V.cable_nominal_clamped_polar_v1(readings, thetas)
    exact_intervals = V.cable_displacement_interval_v2(readings, thetas, quantum, theta_w)
    contained, widths_c, widths_e, worst_violation = 0, [], [], F(0)
    for i in range(n):
        out_flag, in_dom = V.cable_angle_domain(thetas[i], theta_w)
        if out_flag:
            outside += 1
            clamped += 1
            domain_ok &= in_dom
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
    rows.append(_row("CABLE_NOMINAL_CLAMPED_V1_A", "PASS" if (nominal_ok and domain_ok and zero_identity) else "FAIL",
                     n=n, clamped_samples=clamped, clamp_within_uncertainty_domain=domain_ok,
                     zero_sample_identity=zero_identity, max_excess_over_tolerance=float(worst_nom),
                     tolerance="4e-15(L_i+L_0) + 4u|dz_ref| per sample, CABLE_NOMINAL_CLAMPED_POLAR_V1"))
    width_ratio = sorted(widths_c[k] / widths_e[k] for k in range(1, n) if widths_e[k] > 0)
    rows.append(_row("CABLE_INTERVAL_V2_A", "PASS" if contained == n else "FAIL", n=n,
                     sound_fraction=contained / n, max_violation_m=float(worst_violation),
                     width_ratio_min_median_max=[width_ratio[0], width_ratio[len(width_ratio) // 2], width_ratio[-1]]
                     if width_ratio else None,
                     tolerance="lo_c <= lo_r + tol and hi_c >= hi_r - tol, tol = 4e-15(L_i+L_0) + 4u max(|lo_r|,|hi_r|)"))
    return rows


def run_observation_domain_v2(spec, lake_root, adapter):
    """Phase A v2 over the full record. No protected data is read. Returns rows per case plus admission."""
    records = {}
    problems = pin_problems(spec)
    if problems:
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_sha256": spec["spec_sha256"],
                "admission": {"status": "REFUSED_ADMISSION", "reasons": problems}, "cases": {}}
    try:
        for case in spec["cases"]:
            records[case["case_key"]] = adapter.admission_record(case["case_key"])
    except Exception as exc:  # admission cannot be evaluated: report, never guess
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_sha256": spec["spec_sha256"],
                "admission": {"status": "NOT_EVALUATED", "reason": str(exc)}, "cases": {}}
    superseded = load_supersession(lake_root)
    admission = admit_cohort(spec, records, superseded)
    out = {}
    if admission["status"] != "ADMITTED":
        return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_sha256": spec["spec_sha256"],
                "admission": admission, "cases": {}}
    for case in spec["cases"]:
        key, kind = case["case_key"], case["kind"]
        streams = source_streams(lake_root, case)
        view = E.load_capture_device_view(lake_root, case["capture_evidence"])
        lpt_times = streams["lpt"]["time_s"]
        rows = [_clock_a_v2(case, adapter, view, expect_no_map=(kind == "PLANAR_CONSTRAINED_GUIDE_JITTER"),
                            lpt_times=lpt_times)]
        ids = source_identity_rows(streams)
        rows.append(_row("OBSERVATION_IDENTITY_A", "NOT_EMITTED", reason="no consumer identity record emitted",
                         source_self_check={k: {"gap_count": v["gap_count"], "strictly_increasing": v["strictly_increasing"],
                                                "sample_count": v["sample_count"]} for k, v in ids.items()},
                         reference=ids))
        if "force" in streams:
            rows.append(E._compare_force_samples(key, adapter, streams["force"]))
            rows.append(E._compare_force_stats(key, adapter, streams["force"]))
        if "lpt" in streams:
            rows.append(E._compare_lpt_samples(key, adapter, streams["lpt"]))
        if kind == "PLANAR_CONSTRAINED_GUIDE":
            rows.append(E._guide_attachment(key, adapter, streams["lpt"]))
        if "angle" in streams:
            manifest = E.load_source_manifest(lake_root, case["source_manifest"])
            quantum, theta_w = E._cable_parameters(manifest)
            rows.extend(_cable_a_v2(case, adapter, streams["angle"], quantum, theta_w))
        rows.append(_refusal_row(case, adapter))
        out[key] = rows
    return {"phase": "A_OBSERVATION_DOMAIN_V2", "spec_sha256": spec["spec_sha256"], "admission": admission,
            "cases": out}


def _refusal_row(case, adapter):
    """REFUSAL_TABLE_B: emitted (code, scope) pairs equal the explicit expectation table in the spec."""
    expected = {tuple(x) for x in case["expected_refusals"]}
    emitted = adapter.refusal_pairs(case["case_key"])
    result = V.compare_refusals(emitted, expected)
    row = _row("REFUSAL_TABLE_B", result["status"], **{k: v for k, v in result.items() if k != "status"})
    slack = case.get("slack_refusal_evidence")
    if slack:
        code = V.SLACK_CODE_CORRESPONDENCE["product_code"]
        present = any(c == code for c, _ in emitted)
        row["slack_correspondence"] = dict(V.SLACK_CODE_CORRESPONDENCE, product_code_emitted=present)
        row["status"] = "PASS" if (present and result["status"] == "PASS") else "FAIL"
    return row


# -------------------------------------------------------- Phase B (protected)

def protected_gate(spec, spec_file_sha256, environ=None, expected_sha256=None):
    """Refuse unless the phase flag, the lead freeze, and the spec hashes all agree."""
    environ = os.environ if environ is None else environ
    if environ.get(PHASE_ENV) != "1":
        raise E.ProtectedPhaseRefused(f"{PHASE_ENV} must be '1'")
    if expected_sha256 is None or expected_sha256 != spec["spec_sha256"]:
        raise E.ProtectedPhaseRefused("expected v2 spec sha256 does not match the spec")
    if environ.get(FROZEN_ENV) != spec["spec_sha256"]:
        raise E.ProtectedPhaseRefused(f"{FROZEN_ENV} must equal the v2 spec sha256 (lead freeze)")
    if not spec_file_sha256:
        raise E.ProtectedPhaseRefused("spec file digest missing")
    return {"gate": "PASSED", "spec_sha256": spec["spec_sha256"], "spec_file_sha256": spec_file_sha256}


def _object_path(lake_root, zone, sha):
    if len(sha) != 64 or sha != sha.lower():
        raise ProtectedReferenceRefused("invalid object digest")
    return Path(lake_root) / zone / "objects/sha256" / sha[:2] / sha


def load_protected_reference(lake_root, package_id, kind=None):
    """Load a package's protected reference ONLY through the index -> catalog -> objects chain.

    protected/references/<package_id>.json {kind, package_id, catalog_sha256}
    protected/objects/sha256/<hh>/<catalog_sha256>  ProtectedReferenceCatalog (self-hashed)
    each files[] entry at protected/objects/sha256/<hh>/<sha256>, verified by sha256 and byte length.
    Returns {"catalog_sha256", "catalog", "files": {role: {"bytes", "sha256", "media_type"}}}.
    """
    index_path = Path(lake_root) / "protected/references" / f"{package_id}.json"
    try:
        index = json.loads(index_path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise ProtectedReferenceRefused(f"index unavailable for {package_id}: {exc}") from exc
    if index.get("kind") != "ProtectedReferenceIndex" or index.get("package_id") != package_id:
        raise ProtectedReferenceRefused("index kind or package id mismatch")
    catalog_sha = index.get("catalog_sha256")
    cat_bytes = _read_verified(_object_path(lake_root, "protected", catalog_sha), catalog_sha, None, "catalog")
    catalog = json.loads(cat_bytes.decode("utf-8"))
    if catalog.get("kind") != "ProtectedReferenceCatalog" or catalog.get("package_id") != package_id:
        raise ProtectedReferenceRefused("catalog kind or package id mismatch")
    files = {}
    for item in catalog["files"]:
        data = _read_verified(_object_path(lake_root, "protected", item["sha256"]), item["sha256"],
                              item["bytes"], item["role"])
        if item["role"] in files:
            raise ProtectedReferenceRefused(f"duplicate catalog role {item['role']}")
        files[item["role"]] = {"name": item["original_relative_path"], "bytes": data, "sha256": item["sha256"],
                               "media_type": item["media_type"]}
    if kind is not None:
        missing = [r for r in ROLES_BY_KIND[kind] if r not in files]
        if missing:
            raise ProtectedReferenceRefused(f"catalog lacks required roles: {missing}")
    return {"catalog_sha256": catalog_sha, "catalog": catalog, "files": files,
            "producer_revision": catalog.get("producer_revision")}


def _read_verified(path, sha, size, label):
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ProtectedReferenceRefused(f"protected object missing: {label}") from exc
    if hashlib.sha256(data).hexdigest() != sha or (size is not None and len(data) != size):
        raise ProtectedReferenceRefused(f"protected object digest or size mismatch: {label}")
    return data


def truth_reference_document(loaded):
    """Parse the registered truth-reference role (gzip when the media type says so) into its writer document.

    The document is the producer's own layout. It is NOT interpreted here. Interpretation requires a
    reviewed normalizer derived from the producer writer code (see normalize_writer_document).
    """
    if ROLE_TRUTH_REFERENCE not in loaded["files"]:
        raise ProtectedReferenceIncomplete("catalog has no truth-reference role")
    entry = loaded["files"][ROLE_TRUTH_REFERENCE]
    raw = entry["bytes"]
    if entry["media_type"] in ("application/gzip", "application/x-gzip"):
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def normalize_writer_document(kind, loaded, source_manifest=None):
    """Normalize the verified catalog roles with the versioned truth normalizer (truth_normalizer.py)."""
    try:
        return TN.normalize_reference(kind, loaded["files"], source_manifest)
    except TN.NormalizationRefused as exc:
        raise ProtectedReferenceIncomplete(f"{kind}: {exc}") from exc


def normalized_from_document(doc):
    """Validate a normalized comparison input (the output of a reviewed normalizer)."""
    if doc.get("kind") != NORMALIZED_REFERENCE_KIND:
        raise ProtectedReferenceIncomplete("normalized reference kind mismatch")
    for field in ("clocks", "force_true_sample_times_s", "force_reference", "force_noise_sd_n"):
        if field not in doc:
            raise ProtectedReferenceIncomplete(f"normalized reference lacks {field}")
    return doc


# Phase B comparisons. Inputs are the consumer extracted values and the normalized reference.

def clock_containment_b(consumer_nominal_text, b_total, lpt_window_native_s, clocks):
    """Relative map containment: |consumer nominal map - true relative map| <= B_total at every LPT sample in the window."""
    alpha_c = R.parse_rational(consumer_nominal_text["nominal_alpha"])
    beta_c = R.parse_rational(consumer_nominal_text["nominal_beta"])
    res = R.relative_map_check(alpha_c, beta_c, F(b_total), lpt_window_native_s, clocks["lpt"], clocks["force"])
    return dict(status="PASS" if res["pass"] else "FAIL", max_error_s=float(res["max_error_s"]),
                B_total_s=float(res["B_total_s"]), margin_s=float(res["margin_s"]), points=res["points"],
                statistical=False)


def force_stats_b(consumer_stats, ref_force, native_times, sigma_n, step, n_window=None):
    """Statistical FORCE comparison over the full window against the noiseless model at the true instants.

    ref_force: {'left': [..], 'right': [..]} model values at the acquisition instants (exact floats).
    sigma_n: {'left': sd, 'right': sd} per-channel post-filter noise SD (spatial: SOURCE noise_sd_n).
    Thresholds from references_v2: mean K_SD sigma/sqrt(n) (x sqrt2 for total) + step/2; peak z sigma + step/2;
    integral K_SD sigma sqrt(sum w^2) + step/2 sum w, on the native (nominal) trapezoid weights.
    """
    n = len(ref_force["left"]) if n_window is None else n_window
    left, right = [float(x) for x in ref_force["left"]], [float(x) for x in ref_force["right"]]
    total = [a + b for a, b in zip(left, right)]
    weights = V.trapezoid_weights(native_times)
    series = {"left": left, "right": right, "total": total}
    sig_left, sig_right = float(sigma_n["left"]), float(sigma_n["right"])
    out = {}
    for name, values in series.items():
        # Total: the two independent channel draws give SD sqrt(sig_L^2 + sig_R^2) and two quantization
        # errors of at most step/2 each. Passing 2*step with the combined SD gives the total threshold.
        if name == "total":
            sigma, step_eff = math.sqrt(sig_left ** 2 + sig_right ** 2), 2 * step
        else:
            sigma, step_eff = (sig_left if name == "left" else sig_right), step
        ref_mean = sum(values) / n
        ref_peak = max(abs(v) for v in values)
        ref_int = _trapz(native_times, values)
        thresholds = {
            "mean": V.force_mean_threshold(sigma, n, step_eff),
            "peak": V.force_peak_threshold(sigma, n, step_eff),
            "integral": V.force_integral_threshold(sigma, weights, step_eff),
        }
        refs = {"mean": ref_mean, "peak": ref_peak, "integral": ref_int}
        cons = consumer_stats.get(name, {}) if consumer_stats else {}
        metrics = {}
        for metric in ("mean", "peak", "integral"):
            value = cons.get(metric)
            if value is None:
                metrics[metric] = dict(status="NOT_EMITTED", reference=refs[metric], threshold=thresholds[metric])
                continue
            diff = abs(float(value) - refs[metric])
            metrics[metric] = dict(status="PASS" if diff <= thresholds[metric] else "FAIL", consumer=float(value),
                                   reference=refs[metric], abs_diff=diff, threshold=thresholds[metric],
                                   statistical=True, allowance_N=float(V.FORCE_MODEL_DISCREPANCY_ALLOWANCE_N))
        out[name] = metrics
    return out


def _trapz(times, values):
    t = [float(v) for v in times]
    total = 0.0
    for k in range(len(t) - 1):
        total += (t[k + 1] - t[k]) * (values[k] + values[k + 1]) / 2
    return total


def cable_containment_b(intervals, true_dz, window=None):
    """Per-sample containment of the true vertical displacement in the consumer interval (B).

    The reference is sampled at the true acquisition instants, matching the observed encoder and angle.
    The timing discrepancy allowance is therefore zero. window: sample positions (pre-release prefix) or None.
    """
    idx = range(len(intervals)) if window is None else window
    contained, worst, widths = 0, 0.0, []
    for k in idx:
        lo, hi = intervals[k]
        z = float(true_dz[k])
        viol = max(float(lo) - z, z - float(hi), 0.0)
        worst = max(worst, viol)
        contained += viol == 0.0
        widths.append(float(hi) - float(lo))
    count = len(list(idx))
    widths.sort()
    return dict(status="PASS" if contained == count else "FAIL", n=count,
                containment_fraction=contained / count, max_violation_m=worst,
                width_min_median_max_m=[widths[0], widths[len(widths) // 2], widths[-1]] if widths else None,
                statistical=False, allowance_m=0.0)


def event_brackets_b(brackets):
    """Brackets are compared only when emitted. The v2 extraction emits none, so NOT_EMITTED."""
    if brackets is None:
        return dict(status="NOT_EMITTED")
    raise NotImplementedError("event bracket units must be declared before comparison")


# ----------------------------------------------------- receipts and publication

def build_execution_receipt(*, case_key, attempt_id, bundle_sha256, spec_sha256, spec_file_sha256,
                            catalog_sha256, evaluator_commit, started_utc, finished_utc, outcomes_sha256):
    """Per-case execution receipt (not published as an EvaluationReceipt by itself)."""
    return {"case_key": case_key, "consumer_attempt_id": attempt_id, "result_bundle_sha256": bundle_sha256,
            "spec_sha256": spec_sha256, "spec_file_sha256": spec_file_sha256,
            "protected_reference_catalog_sha256": catalog_sha256, "evaluator_commit": evaluator_commit,
            "started_utc": started_utc, "finished_utc": finished_utc, "outcomes_sha256": outcomes_sha256}


def canonical_record_bytes(obj):
    return E.canonical_bytes(obj)


def build_evaluation_receipt(*, execution_id, spec_file_sha256, result_bundle_sha256, catalog_sha256,
                             outcomes_bytes, disposition):
    """EvaluationReceipt per docs/lake exchange-v1: specification and outcomes are file-byte digests."""
    return {"kind": "EvaluationReceipt", "schema_version": "1.0", "execution_id": execution_id,
            "specification": spec_file_sha256, "result_bundle": result_bundle_sha256,
            "protected_reference": catalog_sha256, "outcomes": hashlib.sha256(outcomes_bytes).hexdigest(),
            "disposition": disposition}


def publish_evaluation_cli(lake_root, attempt_id, receipt_path, spec_path, outcomes_path, bsg_root, python):
    """Run the lake command. Exit status and stderr are returned to the caller, never swallowed."""
    proc = subprocess.run([python, "-m", "scripts.biomechanics_lake", "--root", str(lake_root),
                           "publish-evaluation", attempt_id, str(receipt_path), str(spec_path), str(outcomes_path)],
                          cwd=bsg_root, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"publish-evaluation failed: {proc.stderr[-400:]}")
    return proc.stdout


def _read_stored(lake_root, sha):
    """Protected object bytes for a digest. A missing object is a refusal, never a silent pass."""
    try:
        return _object_path(lake_root, "protected", sha).read_bytes()
    except OSError as exc:
        raise RuntimeError(f"protected object missing: {sha}") from exc


def readback_evaluation(lake_root, execution_id, receipt_bytes, spec_bytes, outcomes_bytes):
    """Read the published evaluation objects back from the protected store and compare bytes.

    Checks the PublicationReceipt, the evaluation object, and the specification and outcomes objects
    stored under their file-byte digests.
    """
    pub_path = Path(lake_root) / "evaluations/protected" / f"{execution_id}.json"
    pub = json.loads(pub_path.read_bytes().decode("utf-8"))
    if pub.get("publication_id") != execution_id or pub.get("zone") != "evaluations-protected":
        raise RuntimeError("evaluation publication receipt mismatch")
    stored = _read_stored(lake_root, pub["manifest"])
    if stored != receipt_bytes:
        raise RuntimeError("stored EvaluationReceipt bytes differ")
    checks = {"evaluation": True}
    for name, data in (("specification", spec_bytes), ("outcomes", outcomes_bytes)):
        sha = hashlib.sha256(data).hexdigest()
        if _read_stored(lake_root, sha) != data:
            raise RuntimeError(f"stored {name} bytes differ")
        checks[name] = True
    return {"status": "READBACK_VERIFIED", "checks": checks, "manifest_sha256": pub["manifest"]}
