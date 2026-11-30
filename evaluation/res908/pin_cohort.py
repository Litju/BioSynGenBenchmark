"""Pin the RES-908 v2 final cohort to its publication. Deterministic; writes spec-v2.json and spec-v2.sha256.

Usage (from the worktree root):
    <venv python> -m evaluation.res908.pin_cohort --publication-log LOG.jsonl [--check]

LOG.jsonl has one JSON object per line, one per package:
    package_id, attempt_id, source_manifest_sha256, consumer_revision, native_build,
    image_id, projection_id, projection_policy

Validation (all must hold, else nothing is written and the exit status is 1):
  - exactly the eight spec packages, each once; no extra package
  - attempt_id starts with plate2bar-, is unique, and is not listed in any SUPERSESSION index
  - source_manifest_sha256 equals the spec's SOURCE manifest digest for that package
  - consumer_revision is a 40-hex value different from the superseded 17437d00 head
  - consumer_revision, native_build, image_id, projection_id and projection_policy are identical across the cohort
    and are not placeholders

On success the consumer pins and the case attempt ids are written, spec_sha256 is recomputed with the same
canonical rule as the generator, and spec-v2.sha256 is rewritten. The output is a pure function of the spec
and the log bytes: running it twice gives identical files. --check validates without writing.

No protected path is read. Supersession and SOURCE digests come from the public lake.
"""

import argparse
import copy
import hashlib
import json
import os
import re
from pathlib import Path

from . import evaluate as E
from . import evaluate_v2 as E2

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "spec-v2.json"
HASH_PATH = HERE / "spec-v2.sha256"
SUPERSEDED_HEAD = "17437d0078a1b64e47f39c0cd757beeba9435180"
PIN_FIELDS = ("consumer_revision", "native_build", "image_id", "projection_id", "projection_policy")
LOG_FIELDS = frozenset({"package_id", "attempt_id", "source_manifest_sha256", *PIN_FIELDS})
PLACEHOLDER = "PENDING_PUBLICATION"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class PinRefused(RuntimeError):
    """The publication log does not match the spec, or the cohort is not a single consistent publication."""


def load_log(path):
    """Parse the JSON-lines log. Returns (records, log_sha256). Rejects unknown or missing fields."""
    data = Path(path).read_bytes()
    records = []
    for number, line in enumerate(data.decode("utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        if set(rec) != LOG_FIELDS:
            raise PinRefused(f"line {number}: fields must be exactly {sorted(LOG_FIELDS)}")
        records.append(rec)
    return records, hashlib.sha256(data).hexdigest()


def validate(spec, records, superseded):
    """Return a list of refusal reasons. An empty list means the log can pin the spec."""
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
    for field in PIN_FIELDS:
        values = {str(r[field]) for r in records}
        if len(values) != 1:
            reasons.append(f"cohort does not share one {field}")
        if any(not v or v.startswith(PLACEHOLDER) for v in values):
            reasons.append(f"{field} is empty or a placeholder")
    return reasons


def pin(spec, records, log_sha256):
    """Return a new spec with the publication pins and a recomputed spec_sha256. The input is not modified."""
    out = copy.deepcopy(spec)
    by_package = {r["package_id"]: r for r in records}
    for case in out["cases"]:
        case["consumer_attempt_id"] = by_package[case["package_id"]]["attempt_id"]
    first = records[0]
    consumer = out["consumer"]
    for field in PIN_FIELDS:
        consumer[field] = first[field]
    consumer["pin_status"] = "PINNED_PUBLICATION"
    consumer["publication_log_sha256"] = log_sha256
    out["spec_sha256"] = E.spec_digest(out)
    return out


def serialize(spec):
    """Canonical spec bytes and the committed hash-file text. Deterministic."""
    data = E.canonical_bytes(spec)
    hash_text = f"{spec['spec_sha256']}  spec-v2.json\n"
    return data, hash_text


def _write_atomic(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def run(log_path, *, spec_path=SPEC_PATH, hash_path=HASH_PATH, lake_root=E2.LAKE_ROOT_DEFAULT, check=False):
    spec = json.loads(Path(spec_path).read_bytes().decode("utf-8"))
    if E.spec_digest(spec) != spec["spec_sha256"]:
        raise PinRefused("input spec_sha256 does not match its canonical content")
    records, log_sha = load_log(log_path)
    superseded = E2.load_supersession(lake_root)
    reasons = validate(spec, records, superseded)
    if reasons:
        raise PinRefused("; ".join(reasons))
    pinned = pin(spec, records, log_sha)
    data, hash_text = serialize(pinned)
    if check:
        return {"status": "VALID_NOT_WRITTEN", "spec_sha256": pinned["spec_sha256"]}
    _write_atomic(Path(spec_path), data)
    _write_atomic(Path(hash_path), hash_text.encode("ascii"))
    return {"status": "PINNED", "spec_sha256": pinned["spec_sha256"],
            "file_sha256": hashlib.sha256(data).hexdigest(), "publication_log_sha256": log_sha}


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
