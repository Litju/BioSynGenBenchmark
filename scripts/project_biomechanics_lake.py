"""Build disposable Parquet projections from finalized SOURCE publications."""

import argparse
import json
from pathlib import Path

from biosyngen_benchmark.lake import Lake, VERSION, canonical, digest, guarded, read_record


def project(lake, destination, connection, dataset_id, version):
    membership = []
    source_bytes = {}
    dataset = lake.get_dataset(dataset_id, version)
    dataset_sha = digest(canonical(dataset))
    for sha in dataset["packages"]:
        package = lake.get_package(dataset_id, version, sha)
        receipt_sha = package["generation_receipt"]
        receipt = read_record(lake.root / "catalog/publications" / f"{receipt_sha}.json", "GenerationReceipt")
        total = sum(obj["bytes"] for obj in package["artifacts"])
        source_bytes.update((obj["sha256"], obj["bytes"]) for obj in package["artifacts"])
        membership.append((
            VERSION, dataset_id, version, dataset_sha, sha, receipt_sha,
            package["profile"], package["disposition"], package["acquisition_id"],
            receipt["acquisition_specification"], receipt["world_id"], receipt["model_and_parameters"],
            receipt["execution_id"], receipt["producer_commit"], receipt["producer_tree"], total,
        ))
    connection.execute("""
        CREATE TABLE dataset_membership (
            schema_version VARCHAR NOT NULL, dataset_id VARCHAR NOT NULL, dataset_version VARCHAR NOT NULL,
            dataset_manifest_sha256 VARCHAR NOT NULL, package_sha256 VARCHAR NOT NULL,
            generation_receipt_sha256 VARCHAR NOT NULL, profile VARCHAR NOT NULL, disposition VARCHAR NOT NULL,
            acquisition_id VARCHAR NOT NULL, acquisition_specification_sha256 VARCHAR NOT NULL,
            world_id VARCHAR NOT NULL, model_and_parameters_sha256 VARCHAR NOT NULL, execution_id VARCHAR NOT NULL,
            producer_commit VARCHAR NOT NULL, producer_tree VARCHAR NOT NULL, source_bytes BIGINT NOT NULL,
            PRIMARY KEY (dataset_id, dataset_version, acquisition_id)
        )
    """)
    connection.executemany("INSERT INTO dataset_membership VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           membership)
    views = {
        "generation_runs": "execution_id, producer_commit, producer_tree",
        "physical_worlds": "world_id, model_and_parameters_sha256, execution_id",
        "acquisitions": "acquisition_id, package_sha256, generation_receipt_sha256, profile, disposition, "
                        "acquisition_specification_sha256, world_id, execution_id, source_bytes",
    }
    for name, fields in views.items():
        connection.execute(f"CREATE VIEW {name} AS SELECT DISTINCT schema_version, {fields} FROM dataset_membership")
    destination = guarded(destination)
    destination.mkdir()
    for name in ("dataset_membership", *views):
        connection.execute(f"COPY {name} TO ? (FORMAT PARQUET)", [str(destination / f"{name}.parquet")])
    rows = connection.execute("""
        SELECT profile, disposition, count(*) AS acquisitions, sum(source_bytes) AS bytes
        FROM read_parquet(?) GROUP BY ALL ORDER BY profile, disposition
    """, [str(destination / "acquisitions.parquet")]).fetchall()
    report = {
        "schema_version": VERSION,
        "dataset_manifest_sha256": dataset_sha,
        "dataset_membership_rows": len(membership),
        "source_object_bytes": sum(source_bytes.values()),
        "coverage": [dict(profile=p, disposition=d, acquisitions=n, bytes=b) for p, d, n, b in rows],
        "consumer_results": "EVIDENCE_PENDING",
    }
    with (destination / "projection.json").open("xb") as stream:
        stream.write(canonical(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("dataset_id")
    parser.add_argument("version")
    args = parser.parse_args()
    try:
        import duckdb
    except ModuleNotFoundError:
        parser.error("DuckDB is required for the optional Parquet projection")
    with duckdb.connect(":memory:") as connection:
        print(json.dumps(project(Lake(args.root), args.out, connection, args.dataset_id, args.version), indent=2))


if __name__ == "__main__":
    main()
