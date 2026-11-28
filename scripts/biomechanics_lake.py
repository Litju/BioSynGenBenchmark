"""Command-line interface to the local biomechanics lake."""

import argparse
import json
from pathlib import Path

from biosyngen_benchmark.lake import Lake, SPEC, read_record
from biosyngen_benchmark.lake_results import publish_evaluation, publish_result, read_published_result, verify_result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "list", "reconcile"):
        commands.add_parser(command)
    publish = commands.add_parser("publish-source")
    publish.add_argument("dataset", type=Path)
    publish.add_argument("--case", nargs=4, action="append", required=True,
                         metavar=("SOURCE_ROOT", "PACKAGE", "RECEIPT", "TRUSTED_RECEIPT_SHA"))
    for command in ("verify", "extract"):
        sub = commands.add_parser(command)
        sub.add_argument("dataset")
        sub.add_argument("version")
        sub.add_argument("package")
        if command == "extract":
            sub.add_argument("destination", type=Path)
    validate = commands.add_parser("validate-record")
    validate.add_argument("kind", choices=SPEC["records"])
    validate.add_argument("record", type=Path)
    for command in ("validate-result", "publish-result"):
        result_bundle = commands.add_parser(command)
        result_bundle.add_argument("dataset")
        result_bundle.add_argument("version")
        for field in ("artifacts", "bundle", "specification", "attempt"):
            result_bundle.add_argument(field, type=Path)
    commands.add_parser("get-result").add_argument("result_id")
    evaluation = commands.add_parser("publish-evaluation")
    evaluation.add_argument("result_id")
    for field in ("evaluation", "specification", "outcomes"):
        evaluation.add_argument(field, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "validate-record":
            result = read_record(args.record, args.kind)
        else:
            lake = Lake(args.root)
            if args.command == "init":
                result = {"schema_sha256": lake.initialize()}
            elif args.command in ("list", "reconcile"):
                result = lake.list_datasets()
            elif args.command == "verify":
                result = lake.get_package(args.dataset, args.version, args.package)
            elif args.command == "extract":
                result = lake.materialize_source(args.dataset, args.version, args.package, args.destination)
            elif args.command in ("validate-result", "publish-result"):
                action = publish_result if args.command == "publish-result" else verify_result
                result = action(
                    lake, args.dataset, args.version, args.artifacts,
                    read_record(args.bundle, "ResultBundleManifest"),
                    read_record(args.specification, "AnalysisSpecification"),
                    read_record(args.attempt, "AnalysisAttemptReceipt"),
                )
            elif args.command == "get-result":
                result = read_published_result(lake, args.result_id)
            elif args.command == "publish-evaluation":
                result = publish_evaluation(lake, args.result_id, read_record(args.evaluation, "EvaluationReceipt"),
                                            args.specification, args.outcomes)
            else:
                dataset = read_record(args.dataset, "DatasetManifest")
                submissions = [
                    (root, read_record(package, "SourcePackageManifest"),
                     read_record(receipt, "GenerationReceipt"), trusted)
                    for root, package, receipt, trusted in args.case
                ]
                result = {"dataset_sha256": lake.publish_source(dataset, submissions)}
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
