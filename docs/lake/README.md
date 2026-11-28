# Biomechanics lake exchange 1.0

The versioned exchange records in [exchange-v1.json](exchange-v1.json) wrap original artifacts. Native instrument profiles retain their own validation and meaning. Record identities use lowercase hexadecimal SHA-256 over canonical record bytes. Canonical records are UTF-8 JSON with sorted keys, ASCII escaping, compact separators, integers for counts, no nonfinite values, and one terminal LF. Artifact identities hash the original bytes.

A dataset ID and version identify an immutable membership record. Package identity binds acquisition occurrence, profile, producer receipt and exact inventory. A generation receipt distinguishes the physical world, simulation execution, trajectory and acquisition specification. These are opaque IDs unless the corresponding field explicitly calls for a digest. Analysis specifications identify a method configuration, while each execution has its own attempt ID. Scientific disposition and publication integrity are separate.

Artifact paths are relative slash-separated paths. The local SOURCE profile uses the original SOURCE and DIAGNOSTICS trees for observations and source-visible capture evidence. Protected reference digests and protected catalogs belong in the evaluator zone. A source-backed publication must bind trusted producer evidence. Unkeyed digests verify integrity against a trusted expected digest. They provide no signature or proof of execution on their own.

On the filesystem, the dataset record is the visibility boundary. Writers sync staged file contents before publishing via a same-volume hard link that refuses replacement. Consumers discover only dataset records, then resolve their referenced package and SOURCE objects. Interrupted writers may leave unreachable objects or staging evidence. There is no automatic deletion. Machine power-loss durability and access control require separate qualification.

## Local commands

Run from the BioSynGenBenchmark checkout. Initialize an empty or existing local lake directory:

```powershell
python -m scripts.biomechanics_lake --root E:/Data/Lake/Biomechanics init
python -m scripts.biomechanics_lake --root E:/Data/Lake/Biomechanics reconcile
```

Use `publish-source` with a canonical dataset record and one `--case SOURCE_ROOT PACKAGE RECEIPT TRUSTED_RECEIPT_SHA` per acquisition. SOURCE_ROOT is a case view containing the original SOURCE and optional DIAGNOSTICS directories. Obtain the receipt SHA from the trusted producer execution authority. The filesystem layer verifies bytes and receipt bindings. Producer-specific admission and scientific checks belong to the producer and independent verifier.

Use `list` to discover finalized datasets, `verify DATASET VERSION PACKAGE_SHA` to verify membership and bytes, and `extract DATASET VERSION PACKAGE_SHA NEW_DIRECTORY` to materialize the exact inventory. `validate-record KIND FILE` checks exchange shape. `validate-result DATASET VERSION ARTIFACT_DIRECTORY BUNDLE SPECIFICATION ATTEMPT` checks a consumer result's lineage and full artifact inventory. The three canonical records are supplied separately from the artifact directory. This verifies custody. Consumer emission and scientific evaluation require their own execution evidence.

This implementation assumes ACL-controlled roots with no concurrent untrusted directory writers. Reparse-point checks catch static filesystem aliases. The active process account can still access any filesystem path allowed by its OS permissions. Provision and verify separate runtime access before exposing protected data.

## RES-524 development producer

Given the trusted hashes printed by the RES-524 execution and sealing process,
publish the sealed development successor with:

```powershell
python -m scripts.publish_res524_lake --lake-root E:/Data/Lake/Biomechanics --run RUN --handoff HANDOFF_SHA --execution-a TRUSTED_A --execution-b TRUSTED_B --version 3
```

Each package contains the original per-case SOURCE relative paths and the
separately captured DIAGNOSTICS file. The transfer checks the original
handoff hashes and reruns the native SOURCE verifier. It therefore preserves
the original recording manifests and physical observations. The dataset is
development evidence for the three registered cases.
Version 2 corrects the deadlift package's envelope profile spelling. Version 1
remains available for reproducibility. Both versions reference the same SOURCE
objects and acquisition occurrences.

## Rebuildable SOURCE analytics

With DuckDB installed, build a fresh Parquet projection of one finalized
dataset version:

```powershell
python -m scripts.project_biomechanics_lake --root E:/Data/Lake/Biomechanics --out E:/Data/Lake/Biomechanics/analytics/planar-v2 res524-planar-development 2
```

The parquet tables cover dataset membership, generation runs, scoped physical
worlds and acquisitions. Dataset membership is keyed by dataset, version and
acquisition, with the dataset manifest, package and receipt digests as its
lineage. Other tables use their corresponding IDs. Identity and disposition
columns are non-null strings. `source_bytes` is a non-null integer byte count
per package. Join on the declared IDs and select one version per dataset when
counting acquisitions across projections. `projection.json` is written last
and records the input dataset manifest digest. Consumer metrics and
comparisons remain evidence pending until sealed outputs exist.

Version 3 adds `DIAGNOSTICS/geometry_witness.json` to each constrained-guide
package. The witness binds the exact extracted `SOURCE/manifest.json` SHA-256
and covers the ideal apparatus only. The separate capture authority still
controls synchronization, including the jitter refusal. The deadlift package
is unchanged. Versions 1 and 2 remain immutable.

## Immutable result and evaluation publication

Use `publish-result DATASET VERSION ARTIFACT_DIRECTORY BUNDLE SPECIFICATION
ATTEMPT` with the same inputs as `validate-result`. It installs exact result
bytes and canonical records under `results/objects/sha256`, then finalizes
`results/plate2bar/<attempt_id>.json`. Use `get-result ATTEMPT_ID` to resolve
the finalized bundle and verify its object inventory.

The evaluator uses `publish-evaluation ATTEMPT_ID RECEIPT SPECIFICATION
OUTCOMES` after the named result has been finalized and the reference steward
has registered the exact reference in the protected object store. Both
supplied file hashes must match the evaluation receipt. Evaluator objects and
the finalization marker under `evaluations/protected` require evaluator ACLs.
Neither command confers scientific acceptance. Retries with identical content
are idempotent. Changed content under the same identity is refused.

The separately identified `res524-slack-negative/2` packages the deadlift
slack control from two independently launched, pinned executions. Generate
with `scripts.execute_res524_pilot --slack` in a fresh run directory containing
the historical slack configuration as `pilot.json`. Publish with
`scripts.publish_res524_lake --slack` and both exact execution receipt hashes.
The source-bound `DIAGNOSTICS/slack_refusal.json` records the independently
verified vertical-reconstruction refusal. Bounded synchronization is a
separate disposition. Version 2 labels the artifact `slack-refusal` for
role-based consumers. The prior version remains available with the same bytes.

## RES-840 spatial producer

Run the spatial replay from a clean source checkpoint. Use the SHA-256 of its
qualified `summary.json` to authorize publication:

```powershell
.venv/Scripts/python.exe -m scripts.publish_res840_lake --lake-root E:/Data/Lake/Biomechanics --run QUALIFIED_REPLAY --summary-sha256 TRUSTED_SUMMARY_SHA --version 1
```

The publisher verifies both replica inventories, the producer commit and tree,
and the separate capture authority. The `res840-spatial-hold` dataset carries
the certified static prerequisite, scoped hold results and the controlled
release refusal. Extracted packages include native SOURCE and capture evidence.
Protected static and dynamic reference bytes remain in evaluator custody.
