"""Local exchange storage. Filesystem ACLs are managed by the lake owner."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

SCHEMA = Path(__file__).resolve().parents[1] / "docs/lake/exchange-v1.json"
SCHEMA_BYTES = SCHEMA.read_text(encoding="ascii").encode("ascii")
SPEC = json.loads(SCHEMA_BYTES)
VERSION = SPEC["version"]
ZONES = (
    "catalog/schemas", "catalog/datasets", "catalog/publications",
    "source/objects/sha256", "source/packages",
    "protected/catalog", "protected/objects/sha256", "protected/references",
    "results/objects/sha256", "results/plate2bar",
    "evaluations/development", "evaluations/protected",
    "analytics/generation_runs", "analytics/physical_worlds", "analytics/acquisitions",
    "analytics/analysis_attempts", "analytics/scientific_metrics",
    "analytics/evaluation_results", "analytics/performance_measurements",
    "staging/producer", "staging/consumer", "staging/evaluator",
)
SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.IGNORECASE)
CHUNK = 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def is_hex(value, size):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{" + str(size) + "}", value) is not None


def segments(value):
    require(isinstance(value, str), "path must be a string")
    parts = value.split("/")
    for part in parts:
        require(SEGMENT.fullmatch(part) and not part.endswith(".")
                and not DEVICE.fullmatch(part.split(".")[0]), f"invalid path component {part!r}")
    return parts


def validate_fields(record, fields):
    require(isinstance(record, dict) and record.keys() == fields.keys(), "unexpected record fields")
    for name, kind in fields.items():
        value = record[name]
        if kind in ("digest", "revision"):
            require(is_hex(value, 64 if kind == "digest" else 40), f"invalid {name}")
        elif kind == "digests":
            require(isinstance(value, list) and value and all(is_hex(item, 64) for item in value)
                    and len(set(value)) == len(value), f"invalid {name}")
        elif kind in ("id", "path"):
            parts = segments(value)
            require(kind == "path" or len(parts) == 1, f"invalid {name}")
        elif kind == "count":
            require(type(value) is int and value >= 0, f"invalid {name}")
        elif kind == "string":
            require(isinstance(value, str) and value and len(value) <= 256, f"invalid {name}")
        elif kind == "inventory":
            require(isinstance(value, list) and value, "empty inventory")
            seen = set()
            directories = {}
            for item in value:
                validate_fields(item, SPEC["artifact"])
                parts = segments(item["path"])
                key = item["path"].lower()
                require(key not in seen and key not in directories, "inventory path collision")
                for end in range(1, len(parts)):
                    directory = "/".join(parts[:end])
                    folded = directory.lower()
                    require(folded not in seen and directories.setdefault(folded, directory) == directory,
                            "inventory directory collision")
                seen.add(key)
        else:
            raise ValueError(f"unsupported schema field type {kind}")


def validate(record, kind):
    require(kind in SPEC["records"], "unregistered record kind")
    validate_fields(record, {**SPEC["records"][kind], "kind": "id", "schema_version": "id"})
    require(record["kind"] == kind and record["schema_version"] == VERSION, "unsupported exchange record")
    if kind == "DatasetManifest":
        for key in ("dataset_id", "version"):
            require(record[key] == record[key].lower(), "dataset identity must be lowercase")
    if kind == "SourcePackageManifest":
        paths = {item["path"] for item in record["artifacts"]}
        require("SOURCE/manifest.json" in paths, "missing native SOURCE manifest")
        for path in paths:
            require(path.startswith(("SOURCE/", "DIAGNOSTICS/")), "artifact outside SOURCE exchange")
    return record


def guarded(path):
    """Refuse link and reparse-point ancestors on stable, ACL-controlled trees."""
    path = Path(os.path.abspath(path))
    for node in (*reversed(path.parents), path):
        try:
            info = node.lstat()
        except FileNotFoundError:
            break
        require(not stat.S_ISLNK(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                f"link or reparse point refused: {node}")
    return path


def read_record(path, kind):
    with guarded(path).open("rb") as stream:
        data = stream.read(16 * CHUNK + 1)
    require(len(data) <= 16 * CHUNK, "record exceeds size limit")
    record = validate(json.loads(data), kind)
    require(data == canonical(record), "noncanonical record")
    return record


def fingerprint(path, sink=None):
    hasher = hashlib.sha256()
    size = 0
    path = guarded(path)
    require(stat.S_ISREG(path.stat().st_mode), f"regular file required: {path}")
    with path.open("rb") as stream:
        while block := stream.read(CHUNK):
            hasher.update(block)
            size += len(block)
            if sink is not None:
                sink.write(block)
    return hasher.hexdigest(), size


def install(staged, final, expected):
    final = guarded(final)
    final.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(staged, final)
    except FileExistsError:
        require(fingerprint(final) == expected, f"immutable collision: {final}")


class Lake:
    def __init__(self, root):
        self.root = guarded(root)

    def initialize(self):
        for zone in ZONES:
            guarded(self.root / zone).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.root / "staging/producer") as folder:
            self._write(Path(folder) / "schema", self._schema_path(), SCHEMA_BYTES)
        return digest(SCHEMA_BYTES)

    def _schema_path(self):
        return self.root / "catalog/schemas" / f"{digest(SCHEMA_BYTES)}.json"

    def _write(self, staged, final, data):
        require(len(data) <= 16 * CHUNK, "record exceeds size limit")
        with staged.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        install(staged, final, (digest(data), len(data)))

    def _object(self, sha):
        return self._zone_object("source", sha)

    def _zone_object(self, zone, sha):
        require(zone in ("source", "results", "protected"), "invalid object zone")
        require(is_hex(sha, 64), "invalid object digest")
        return guarded(self.root / zone / "objects/sha256" / sha[:2] / sha)

    def _install_artifact(self, staged, path, item, zone):
        with staged.open("xb") as stream:
            actual = fingerprint(path, stream)
            stream.flush()
            os.fsync(stream.fileno())
        require(actual == (item["sha256"], item["bytes"]), f"{zone} changed: {item['path']}")
        install(staged, self._zone_object(zone, item["sha256"]), actual)
        staged.unlink()

    def _dataset(self, dataset_id, version):
        for identity in (dataset_id, version):
            require(len(segments(identity)) == 1 and identity == identity.lower(), "invalid dataset identity")
        return guarded(self.root / "catalog/datasets" / dataset_id / f"{version}.json")

    def _package(self, sha):
        require(is_hex(sha, 64), "invalid package digest")
        path = self.root / "source/packages" / f"{sha}.json"
        package = read_record(path, "SourcePackageManifest")
        require(digest(canonical(package)) == sha, "package identity mismatch")
        receipt_sha = package["generation_receipt"]
        receipt = read_record(self.root / "catalog/publications" / f"{receipt_sha}.json", "GenerationReceipt")
        self._bind_receipt(package, receipt, receipt_sha)
        return package

    @staticmethod
    def _bind_receipt(package, receipt, trusted_sha):
        require(trusted_sha == package["generation_receipt"] == digest(canonical(receipt)),
                "generation receipt binding mismatch")
        require(receipt["source_inventory"] == digest(canonical(package["artifacts"]))
                and receipt["acquisition_id"] == package["acquisition_id"],
                "generation receipt inventory or acquisition mismatch")

    def get_dataset(self, dataset_id, version):
        record = read_record(self._dataset(dataset_id, version), "DatasetManifest")
        require((record["dataset_id"], record["version"]) == (dataset_id, version), "dataset identity mismatch")
        for sha in record["packages"]:
            self._verify_objects(self._package(sha))
        return record

    def list_datasets(self):
        require(fingerprint(self._schema_path()) == (digest(SCHEMA_BYTES), len(SCHEMA_BYTES)),
                "schema inventory mismatch")
        folder = guarded(self.root / "catalog/datasets")
        return [self.get_dataset(dataset.name, record.stem)
                for dataset in sorted(folder.iterdir()) if guarded(dataset).is_dir()
                for record in sorted(guarded(dataset).glob("*.json"))]

    def get_package(self, dataset_id, version, sha):
        require(sha in self.get_dataset(dataset_id, version)["packages"], "package is outside dataset")
        return self._package(sha)

    def _verify_objects(self, package):
        for item in package["artifacts"]:
            require(fingerprint(self._object(item["sha256"])) == (item["sha256"], item["bytes"]),
                    f"object mismatch: {item['path']}")

    def publish_source(self, dataset, submissions):
        """Publish exact inventories admitted by an externally trusted receipt hash."""
        require(fingerprint(self._schema_path()) == (digest(SCHEMA_BYTES), len(SCHEMA_BYTES)),
                "schema inventory mismatch")
        validate(dataset, "DatasetManifest")
        submitted = {}
        for source, package, receipt, trusted_sha in submissions:
            validate(package, "SourcePackageManifest")
            validate(receipt, "GenerationReceipt")
            self._bind_receipt(package, receipt, trusted_sha)
            base = guarded(source)
            expected = {item["path"] for item in package["artifacts"]}
            actual = set()
            for zone in ("SOURCE", "DIAGNOSTICS"):
                folder = guarded(base / zone)
                if zone == "DIAGNOSTICS" and not folder.exists():
                    continue
                pending = [folder]
                while pending:
                    for child in pending.pop().iterdir():
                        inspected = guarded(child)
                        if inspected.is_dir():
                            pending.append(inspected)
                        else:
                            actual.add(inspected.relative_to(base).as_posix())
            require(expected == actual, "source inventory mismatch")
            sha = digest(canonical(package))
            require(sha not in submitted, "duplicate package submission")
            submitted[sha] = (base, package, receipt)
        require(set(submitted) == set(dataset["packages"]), "dataset package inventory mismatch")
        require(len({package["acquisition_id"] for _, package, _ in submitted.values()}) == len(submitted),
                "duplicate acquisition occurrence")

        stage = Path(tempfile.mkdtemp(dir=guarded(self.root / "staging/producer")))
        for sha, (base, package, receipt) in submitted.items():
            trial = stage / sha
            trial.mkdir()
            for index, item in enumerate(package["artifacts"]):
                self._install_artifact(trial / str(index), base / item["path"], item, "source")
            receipt_data = canonical(receipt)
            self._write(trial / "receipt", self.root / "catalog/publications" /
                        f"{package['generation_receipt']}.json", receipt_data)
            self._write(trial / "package", self.root / "source/packages" / f"{sha}.json", canonical(package))
        final = self._dataset(dataset["dataset_id"], dataset["version"])
        self._write(stage / "dataset", final, canonical(dataset))
        for trial in stage.iterdir():
            if trial.is_dir():
                (trial / "receipt").unlink()
                (trial / "package").unlink()
                trial.rmdir()
        (stage / "dataset").unlink()
        stage.rmdir()
        return digest(canonical(dataset))

    def materialize_source(self, dataset_id, version, sha, destination):
        package = self.get_package(dataset_id, version, sha)
        destination = guarded(destination)
        destination.mkdir()
        for item in package["artifacts"]:
            target = guarded(destination / item["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                actual = fingerprint(self._object(item["sha256"]), stream)
            require(actual == (item["sha256"], item["bytes"]), f"object changed: {item['path']}")
        return package
