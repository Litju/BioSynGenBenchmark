"""Pin the RES-908 v2 final cohort. Writes only cohort-pins-v2.json, cohort-pins-v2.sha256 and a byte copy of the
publication log. It never alters spec-v2.json or spec-v2.sha256.

Usage (from the worktree root):
    <venv python> -m evaluation.res908.pin_cohort --publication-log LOG.jsonl [--check]

LOG.jsonl has one JSON object per line, one per package, with exactly these fields:
    package_id, attempt_id, source_manifest_sha256, consumer_revision, native_build,
    image_id, projection_id (per package), projection_policy (dict, cohort-shared)

Validation (all must hold, else nothing is written and the exit status is 1):
  - exactly the eight spec packages, each once; no extra package; attempt ids unique
  - attempt_id starts with plate2bar-, and is not listed in any SUPERSESSION index
  - source_manifest_sha256 equals the spec's SOURCE manifest digest for that package
  - consumer_revision is a 40-hex value different from the superseded 17437d00 head
  - consumer_revision, native_build, image_id and projection_policy are identical across the cohort (projection_policy
    compared in canonical JSON form) and are not placeholders
  - projection_id is not required to be shared: it is pinned per case and must not be a placeholder

The pins file is a pure function of the rules spec and the log bytes; running twice gives identical files.
Phase A and Phase B re-verify the pins against the published bundles; pin_cohort does not do that check.
"""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from . import evaluate_v2 as E2

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "spec-v2.json"
SUPERSEDED_HEAD = "17437d0078a1b64e47f39c0cd757beeba9435180"
COHORT_PIN_FIELDS = ("consumer_revision", "native_build", "image_id", "projection_policy")
LOG_FIELDS = frozenset({"package_id", "attempt_id", "source_manifest_sha256", "projection_id", *COHORT_PIN_FIELDS})
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class PinRefused(RuntimeError):
    """The publication log does not match the rules, or the cohort is not one consistent publication."""


def load_log(path):
    data = Path(path).read_bytes()
    records = []
    for number, line in enumerate(data.decode("utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        if set(rec) != LOG_FIELDS:
            raise PinRefused(f"line {number}: fields must be exactly {sorted(LOG_FIELDS)}")
        records.append(rec)
    return records, data


def validate(spec, records, superseded):
    reasons = []
    expected = {c["package_id"]: c for c in spec["cases"]}
    seen = {}
    for rec in records:
        if rec["package_id"] in seen:
            reasons.append(f"duplicate package {rec['package_id'][:12]}")
        seen[rec["package_id"]] = rec
    missing = sorted(set(expected) - set(seen))
    extra = sorted(set(seen) - set(expected))
    if missing:
        reasons.append(f"log lacks packages {[p[:12] for p in missing]}")
    if extra:
        reasons.append(f"log has packages outside the spec {[p[:12] for p in extra]}")
    attempts = [r["attempt_id"] for r in records]
    if len(set(attempts)) != len(attempts):
        reasons.append("duplicate attempt id in the log")
    for rec in records:
        case = expected.get(rec["package_id"])
        if case is None:
            continue
        if not rec["attempt_id"].startswith("plate2bar-"):
            reasons.append(f"{case['case_key']}: attempt id is not a plate2bar attempt")
        if rec["attempt_id"] in superseded:
            reasons.append(f"{case['case_key']}: attempt {rec['attempt_id']} is superseded")
        if rec["source_manifest_sha256"] != case["source_manifest"]["sha256"]:
            reasons.append(f"{case['case_key']}: SOURCE manifest digest differs from the spec")
    if not all(HEX64.match(r["source_manifest_sha256"] or "") for r in records):
        reasons.append("source_manifest_sha256 must be 64 lowercase hex")
    revisions = {r["consumer_revision"] for r in records}
    if len(revisions) != 1:
        reasons.append("cohort does not share one consumer revision")
    else:
        rev = revisions.pop()
        if not HEX40.match(rev):
            reasons.append("consumer_revision is not a 40-hex commit")
        if rev == SUPERSEDED_HEAD:
            reasons.append("consumer_revision equals the superseded 17437d00 head")
    for field in COHORT_PIN_FIELDS:
        values = {E2.canonical_field(r[field]) for r in records}
        if len(values) != 1:
            reasons.append(f"cohort does not share one {field}")
        if any(not v or v.startswith(E2.PLACEHOLDER) for v in values):
            reasons.append(f"{field} is empty or a placeholder")
    for rec in records:
        if not rec["projection_id"] or str(rec["projection_id"]).startswith(E2.PLACEHOLDER):
            reasons.append(f"{rec['package_id'][:12]}: projection_id is empty or a placeholder")
    return reasons


def build_pins(spec, records, log_sha256):
    by_package = {r["package_id"]: r for r in records}
    cases = []
    for case in sorted(spec["cases"], key=lambda c: c["case_key"]):
        rec = by_package[case["package_id"]]
        cases.append({"case_key": case["case_key"], "package_id": case["package_id"],
                      "consumer_attempt_id": rec["attempt_id"], "projection_id": rec["projection_id"],
                      "source_manifest_sha256": rec["source_manifest_sha256"]})
    first = records[0]
    return {"kind": E2.PINS_KIND, "schema": "RES908-COHORT-PINS-2.0", "rules_revision": "2.0.1",
            "spec_rules_sha256": spec["spec_rules_sha256"],
            "publication_log": "cohort-publication-log-v2.jsonl", "publication_log_sha256": log_sha256,
            "consumer": {f: first[f] for f in COHORT_PIN_FIELDS}, "cases": cases}


def _write_atomic(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def run(log_path, *, spec_path=SPEC_PATH, lake_root=E2.LAKE_ROOT_DEFAULT, pins_path=E2.PINS_PATH,
        sha_path=E2.PINS_SHA_PATH, log_out=E2.PUBLICATION_LOG_PATH, check=False):
    spec = json.loads(Path(spec_path).read_bytes().decode("utf-8"))
    if E2.rules_digest(spec) != spec["spec_rules_sha256"]:
        raise PinRefused("the rules spec does not match its spec_rules_sha256")
    records, log_bytes = load_log(log_path)
    superseded = E2.load_supersession(lake_root)
    reasons = validate(spec, records, superseded)
    if reasons:
        raise PinRefused("; ".join(reasons))
    pins = build_pins(spec, records, hashlib.sha256(log_bytes).hexdigest())
    data = E2.E.canonical_bytes(pins)
    if check:
        return {"status": "VALID_NOT_WRITTEN", "pins_sha256": hashlib.sha256(data).hexdigest()}
    _write_atomic(Path(log_out), log_bytes)
    _write_atomic(Path(pins_path), data)
    _write_atomic(Path(sha_path), f"{hashlib.sha256(data).hexdigest()}  cohort-pins-v2.json\n".encode("ascii"))
    return {"status": "PINNED", "pins_sha256": hashlib.sha256(data).hexdigest(),
            "publication_log_sha256": pins["publication_log_sha256"], "spec_rules_sha256": spec["spec_rules_sha256"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--publication-log", required=True, type=Path)
    parser.add_argument("--check", action="store_true", help="validate without writing")
    parser.add_argument("--lake-root", default=E2.LAKE_ROOT_DEFAULT)
    args = parser.parse_args(argv)
    try:
        result = run(args.publication_log, lake_root=args.lake_root, check=args.check)
    except PinRefused as exc:
        print(f"REFUSED: {exc}")
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
