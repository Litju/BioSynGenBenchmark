# RES-908 trusted reference steward: protected registration report

Scope: copy the exact bytes of the existing, pinned producer TRUTH files into the lake protected
zone (`E:/Data/Lake/Biomechanics/protected`). No reference was regenerated, modified or re-derived.
This report records digests, paths, roles and byte counts only. No protected numeric content was
read into output, logs or messages.

Tool: `scripts/register_protected_reference.py`. Tests: `tests/lake/test_protected_reference.py`
(21 synthetic tests: 13 registry and 8 producer-chain; all pass. With `tests/test_biomechanics_lake.py`, 30 tests in total).

## Result: all eight packages registered and verified

| # | Package | Dataset | Case | Producer revision | Catalog sha256 | Files | Index |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98` (guide) | res524-planar-development v3 | trial-00000524-0000 | 9732c84 (authority recorded) | `d4c4ccfa216ccafe4d1ca2566728e1402869c8978f0737bcc5c10a16c2a9a5bb` | 3 | `protected/references/827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98.json` |
| 2 | `9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b` (jitter) | res524-planar-development v3 | trial-00000524-0002 | 9732c84 (authority recorded) | `83e3231973f1e2c62c82074f9f27848d302edbb2c30fe63eabb172eaeba552af` | 3 | `protected/references/9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b.json` |
| 3 | `bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4` (taut) | res524-planar-development v3 | trial-00000524-0001 | 9732c84 (authority recorded) | `f9cee75ce6a8963fc6166e6c537d3af768a703bb7586cce505de25418791294c` | 6 | `protected/references/bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4.json` |
| 4 | `bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6` (slack) | res524-slack-negative v2 | trial-00000525-0000 | 9732c84 (authority recorded) | `ab1db2b92d80810462247dbcc279d5dfc5c542b965327786158dbf34741013bc` | 6 | `protected/references/bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6.json` |
| 5 | `ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e` | res840-spatial-hold v1 | nominal_0p3s_red_window | 2553b36 (qualified replay) | `1737e73e77d8ce9b51985a1333c804a8ca4d2573e4b7c9d109b9f10cc0aa345a` | 2 | `protected/references/ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e.json` |
| 6 | `bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6` | res840-spatial-hold v1 | bar_push_40N_50ms | 2553b36 (qualified replay) | `7eb04fa67a8e84000afd41a8c226bca75cd870c656c08508b44b16a1b5f353fd` | 2 | `protected/references/bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6.json` |
| 7 | `19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45` | res840-spatial-hold v1 | pelvis_push_60N_100ms | 2553b36 (qualified replay) | `7dded004ab7944314b3ada90d5ccdcda5330556da2ed347435bffb5f316ec3af` | 2 | `protected/references/19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45.json` |
| 8 | `02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508` (release case) | res840-spatial-hold v1 | finger_release_at_1s | 2553b36 (qualified replay) | `b8b913900743e1d5c7c9b62b002a73f22fb0e6b07b7af27b3e8280e37d619db4` | 2 | `protected/references/02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508.json` |

All index paths are under `E:/Data/Lake/Biomechanics/protected/references/`. Each index holds
`{"kind":"ProtectedReferenceIndex","package_id","catalog_sha256"}`. `verify_protected_reference`
re-hashes every catalog and object for all eight (all `VERIFIED_PROTECTED_REFERENCE`). Re-running
`register` returns `EXISTS` for every object and index. The four RES-840 catalog digests are unchanged
from the first registration, so the RES-840 chain still re-derives the same bytes.

## Independent review minors (addressed without changing any catalog)

- RES-840 verifier rows: `verification-a.json` and `verification-b.json` are now checked by content, not only by digest. The two must be equal, must equal the summary's `cases`, must hold one row for the case, and that row must be `source: PASS` with `mechanics` equal to the packaged disposition.
- Producer-chain negative tests (synthetic, through the real `publish_source` path): wrong revision, wrong producer tree, package/replica manifest mismatch, replica inventory mismatch, missing TRUTH listing entry, verifier replay disagreement, and a non-PASS verifier row. Each asserts its specific refusal code.
- `verify_protected_reference` now checks that the catalog `source_manifest_sha256` equals the package `SOURCE/manifest.json` artifact, and that the matching `source/objects` object exists with the declared bytes. A synthetic negative test covers a catalog bound to another manifest.
- Real-data regression after these changes: all eight chains verify, `verify` returns `VERIFIED_PROTECTED_REFERENCE` for all eight, and re-registration returns `EXISTS` for every object and index. No catalog was rewritten.

Open interop issue from the review, not changed here: the catalogs record `original_relative_path` as `TRUTH/<case>/<name>`, and the reviewer reports that the evaluator resolves the bare `<name>`, so it refuses the TRUTH listing. Catalogs are append-only, so the fix belongs on the consumer side or in a new catalog version, which needs owner approval.

## Producer revision authority (RES-524)

- Ancestry: `git merge-base --is-ancestor 9732c84e1737e5e52ec436799a31c439324770e0 8c18d818d580cae81ce7104c52a0e4110fe64401` succeeds. `9732c84` is an ancestor of frozen producer `8c18d818`, 31 commits apart. The tool re-checks this on every RES-524 chain.
- Producer tree recorded by every RES-524 receipt and execution: `16f4b8b62ccbc8da63d0ef7dbfce88a81ea90662` (= `git rev-parse 9732c84^{tree}`).
- Catalog field `producer_revision_authority`: `design-authority-v1 section 0: original planar execution 9732c84 (ancestor of frozen producer 8c18d818)`. This is the authority string as given by the lead. I could not locate the design-authority document in either repository (the only in-repo pin is `docs/i3/RES524_FROZEN_HANDOFF.md`, which names `9732c84` as the BSMB-GENERATOR-1.1 pin). The authority wording is therefore taken on the lead's statement, not verified against source text here.
- RES-840 catalogs carry no authority field: their revision is the owner-named qualified replay.

## Verification chain, RES-524 (planar development v3 and slack control v2)

Shared steps for each package:
1. Dataset membership: `lake.get_dataset` re-verified every package in the dataset and its SOURCE objects.
2. Generation receipt: bound to the package; `acquisition_id` equals `receipt.execution_id + "-" + case`.
3. Producer revision: receipt `producer_commit` = `9732c84`, tree = `16f4b8b6`. Ancestry to `8c18d818` as above.
4. Execution records `execution-a.json` and `execution-b.json`: `replica` and `generator_commit`/`generator_tree` match. Their `run_sha256`, `inventory_sha256` and `verification_sha256` equal the digests of the on-disk `replica-*/run.json`, `replica-*/inventory.json`, and `verification-*.json`.
5. Two independently launched executions: distinct execution ids (planar `a321684c…` and `cee18b22…`; slack `c9948b6e…` and `77382cac…`). `runtime`, `executables` and `launcher_sha256` are identical. `verification-a.json` and `verification-b.json` are equal after parsing.
6. Replica inventories over SOURCE, DIAGNOSTICS and TRUTH: replicas `a` and `b` identical, and equal to each replica's `inventory.json`.
7. Per case: `source_manifest_sha256` and `truth_inventory_sha256` in both execution records equal the on-disk `SOURCE/<case>/manifest.json` and `TRUTH/<case>/checksums.sha256` digests.
8. Package artifact set: the artifacts must equal exactly the replica SOURCE files for the case, plus `DIAGNOSTICS/capture_authority.json`, plus one disposition witness. Each artifact's bytes match.
   - Planar guide and jitter: `DIAGNOSTICS/geometry_witness.json`, regenerated as canonical bytes from the sealed `consumer/handoff.json` case witness, and bound to the manifest digest.
   - Slack: `DIAGNOSTICS/slack_refusal.json`, regenerated as canonical bytes from the case manifest digest and the slack refusal disposition.
   - Planar taut: no witness artifact, as published.
9. TRUTH: flat, closed inventory for each case. `checksums.sha256` lists every other file as `<sha>  <name>` in canonical order, and each digest matches its file. Replicas `a` and `b` agree on every TRUTH file's digest and size.

Replica-level note: the TRUTH replica agreement check compares the two replica copies of every TRUTH file, which is the "both executions agree on TRUTH" requirement, applied to planar and slack alike.

### TRUTH roles per catalog (role, path, bytes, sha256)

Role names map from file name: `checksums.sha256` → truth-checksums; `reference.json` → truth-reference;
`support_intervals.csv` → truth-support-intervals; `context_qualification.json` → truth-context-qualification;
`mechanics_submission.json` → truth-mechanics-submission; `model_events.json` → truth-model-events.

**1. guide, trial-00000524-0000** (catalog `d4c4ccfa…5bb`)

| Role | Path | Bytes | sha256 |
| --- | --- | --- | --- |
| truth-checksums | `TRUTH/trial-00000524-0000/checksums.sha256` | 169 | `a7485c33635396261c45e62579bd3d192be706ac5c1a6670a6b60d8031b020aa` |
| truth-reference | `TRUTH/trial-00000524-0000/reference.json` | 396344 | `8443c26f1cd9f88ed41f47a3f1a9f9691556e3ad8c26e129a7df07453acf45f3` |
| truth-support-intervals | `TRUTH/trial-00000524-0000/support_intervals.csv` | 280969 | `3f44867df53e5c34e225c13c75964df7a0deae42959b31bb3dc8f82624b9e298` |

**2. jitter, trial-00000524-0002** (catalog `83e32319…552af`)

| Role | Path | Bytes | sha256 |
| --- | --- | --- | --- |
| truth-checksums | `TRUTH/trial-00000524-0002/checksums.sha256` | 169 | `b71ac2f56c42f8a49a6e2f275d702698c941faf6efb2a596c3b1d769a8ab53b2` |
| truth-reference | `TRUTH/trial-00000524-0002/reference.json` | 396297 | `f4e02d19e4f79aa71364a9d8fb47ad99442bddc3bcdc1c663fbf132e733411a5` |
| truth-support-intervals | `TRUTH/trial-00000524-0002/support_intervals.csv` | 280969 | `3f44867df53e5c34e225c13c75964df7a0deae42959b31bb3dc8f82624b9e298` |

**3. taut, trial-00000524-0001** (catalog `f9cee75c…294c`)

| Role | Path | Bytes | sha256 |
| --- | --- | --- | --- |
| truth-checksums | `TRUTH/trial-00000524-0001/checksums.sha256` | 438 | `620d076dcde6e0030765ae95544c5c6914aef4c3670b0fc852d0b75a2ace84ca` |
| truth-context-qualification | `TRUTH/trial-00000524-0001/context_qualification.json` | 515 | `581889a1b9fe364e1a7335c9012e920f8ef67efe8691d014e935da52224cfa3e` |
| truth-mechanics-submission | `TRUTH/trial-00000524-0001/mechanics_submission.json` | 18127050 | `58650ccf512858b23f6abafd7f05f9be03bc3f6c75524db1e2b7b59e13fa3a05` |
| truth-model-events | `TRUTH/trial-00000524-0001/model_events.json` | 633 | `2904ba3479b4d7e3b2ffe7843be737876229e6b8fc8e9752fa81552e16487e2b` |
| truth-reference | `TRUTH/trial-00000524-0001/reference.json` | 30938483 | `d349f00a3dd26ff76149e8cac69d11867f9fc730359ede7bb3ac0d964f1485b3` |
| truth-support-intervals | `TRUTH/trial-00000524-0001/support_intervals.csv` | 2234473 | `304683a8f811cb2a6d99e0ebddec51f91ad5b6f6b6bbc0738728f4e760b23bec` |

**4. slack, trial-00000525-0000** (catalog `ab1db2b9…13bc`)

| Role | Path | Bytes | sha256 |
| --- | --- | --- | --- |
| truth-checksums | `TRUTH/trial-00000525-0000/checksums.sha256` | 438 | `771bbe3054d6213fb520c31c199e1bcbe07429e1acd28d3cd8a4ac689ded8b56` |
| truth-context-qualification | `TRUTH/trial-00000525-0000/context_qualification.json` | 515 | `581889a1b9fe364e1a7335c9012e920f8ef67efe8691d014e935da52224cfa3e` |
| truth-mechanics-submission | `TRUTH/trial-00000525-0000/mechanics_submission.json` | 18127050 | `58650ccf512858b23f6abafd7f05f9be03bc3f6c75524db1e2b7b59e13fa3a05` |
| truth-model-events | `TRUTH/trial-00000525-0000/model_events.json` | 633 | `2904ba3479b4d7e3b2ffe7843be737876229e6b8fc8e9752fa81552e16487e2b` |
| truth-reference | `TRUTH/trial-00000525-0000/reference.json` | 30938519 | `10d258945f9898d44883108db21c47d490521da04628a1c91d0d482e4c30eba4` |
| truth-support-intervals | `TRUTH/trial-00000525-0000/support_intervals.csv` | 2234473 | `304683a8f811cb2a6d99e0ebddec51f91ad5b6f6b6bbc0738728f4e760b23bec` |

Observed fact: some TRUTH files are byte-identical across different cases (the guide and jitter
`support_intervals.csv`; the taut and slack `context_qualification.json`, `mechanics_submission.json`,
`model_events.json`, `support_intervals.csv`). Content addressing stores each such object once, which is
why some `object_status` results read `EXISTS`. The reason for the identity was not investigated.

### Chain values, RES-524 (digests only)

| Package | Generation receipt | SOURCE manifest | Execution a | Execution b | Replay runs |
| --- | --- | --- | --- | --- | --- |
| guide | `bba7d2add8916fa4b43dfdf21f7537a105ffab3261292bcce685ae503a1cfaf2` | `0b23dd339daed79ca4aa523be8e4dedf93ed6d593556f9f39204543c42cf0f82` | `execution-a.json` (planar) | `execution-b.json` (planar) | `lake-successor-20261128` |
| jitter | `ee71a3dac315c8be5dadae616cbd4c03754e407ee1a6eecf04538d1667efda09` | `9679d6acf6b9b589cf2bee7b8418b65b2dee992b09ab1a98664ab7993d9f52c8` | planar a | planar b | `lake-successor-20261128` |
| taut | `e8f92aae7d730595321500797c69a91c377a16bb7760e505813cb05bb72dbb0d` | `8bc5b453556001f237031ca467c687fec90286c6d29f3ae8ae4fe21818ac3b99` | planar a | planar b | `lake-successor-20261128` |
| slack | `811982d88f3b427d57b46cbd16c1dcbab7b8dc66ca8add3baf464f8c29ea6e84` | `3424f2bc93e21d0d419b80f8b18140ec1b4c598fde243dd89f3f22bf65e02bfa` | `execution-a.json` (slack) | `execution-b.json` (slack) | `slack-successor-20261128` |

Execution, verification and replay digests are recorded in each catalog's `producer_run.receipts`.

## Verification chain, RES-840 spatial hold (dataset `res840-spatial-hold` v1)

Unchanged from the first registration. Steps: dataset membership; package identity; generation
receipt binding; producer revision `2553b36f38bad7307d429d58950b7c6ee61a3afc`, tree
`b1138dd2c684ae5ab436c4cf1628afe545930e03`; replay summary `039e5c13346f3b99f6759e1a8ac8019162e8281ae0a7346c99995065a4f33368`
bound to the receipt `configuration` and `execution_id`; replica `a`/`b` inventories equal and equal to
the summary `inventory_sha256`; SOURCE manifest digest and `acquisition_id` prefix; package artifacts
equal replica `a` bytes; TRUTH listing exact and equal to the replica `a` file digests.

| Case | SOURCE manifest sha256 | Generation receipt sha256 |
| --- | --- | --- |
| nominal_0p3s_red_window | `1167f5981d1b2faa0c72c2eb8f707d2aec774c26aeb81b8e99b4fd4021186bb7` | `a79b6efb30b41eb0dbf5996e09a732865764e54bbc15763281c00e9c4e5a9018` |
| bar_push_40N_50ms | `0742e3adfafe8bce0993292fdf7d09c8f6333917de6db1378e08e070e0fa3102` | `a77a98587a9af991e07e22612065c176cd096f128171e255228ab87533d9cd59` |
| pelvis_push_60N_100ms | `144b527b3886cdd30ec7ce12e4d450c8d54974299a2ef83ef92dc33c22ebd2f9` | `e69af94de359ba5828da0739edc250fe97d573bc636708c1b139f144bec1577e` |
| finger_release_at_1s | `37b472a23787465a2d7eed7cc3e65563fca98816df05a4cadeed17d18b77042c` | `7a3c5ad9b09b8f01e1603af8cab65115df631340e45d30fcb4b01a658b451fbb` |

### TRUTH roles per catalog, RES-840

Each case holds two files: `truth-reference` (`TRUTH/<case>/reference.json.gz`, application/gzip)
and `truth-checksums` (`TRUTH/<case>/checksums.sha256`, text/plain).

| Case | Role | Bytes | sha256 |
| --- | --- | --- | --- |
| nominal_0p3s_red_window | truth-checksums | 84 | `a146feca0d76382cf3e4badd18bda8ff87d70982054d6b46cbdd8ed544c12422` |
| nominal_0p3s_red_window | truth-reference | 2619942 | `8de11ef8d5432a84767e1f80beed92e0c29dca2f155f5410d46c672ced711e15` |
| bar_push_40N_50ms | truth-checksums | 84 | `2d64f296ec853896d2e19a9c70ef44f8889872d9ca98f6b972e79e2595006108` |
| bar_push_40N_50ms | truth-reference | 17177634 | `468b555d9ba30cf77656413188ba8ab4d04344ffa097594c7b8eaf32601246ea` |
| pelvis_push_60N_100ms | truth-checksums | 84 | `09b9af8822a1545b0031f86a6ae19e0d8053b193e800d248eed1b3a75a10d563` |
| pelvis_push_60N_100ms | truth-reference | 17141234 | `61c19b4ceb129527bc35b514f04c82efc42b6aeaed4a26e64b6c89755edd9bfa` |
| finger_release_at_1s | truth-checksums | 84 | `23c5dd153370db2c77e1070f3b354d4dbc154af8bfb33caa2a18766c605cfa48` |
| finger_release_at_1s | truth-reference | 16519367 | `515fda893e5aa9089e4dad90b64e7d079c482483dc8074e347fc778205438567` |

The RES-840 reference is one gzip per case. Whether it holds static and dynamic references separately
was not checked, because that would require reading protected content.

## Gaps and limits

- Trusted execution hashes: the RES-524 publisher takes the execution receipt hashes as trusted inputs, and
  those trusted values are not recorded in the repository. The chain checks each execution record's own
  recorded digests against the files on disk, and checks both executions against each other. It does not
  authenticate the receipts against an externally trusted value.
- Planar handoff: the witnesses are regenerated from `consumer/handoff.json`, whose own digest is not
  recorded in any catalog. Its case bindings were checked against the replica manifests.
- Authority text: `producer_revision_authority` is recorded as given by the lead, not checked against a source document.
- `publish_evaluation` (`biosyngen_benchmark/lake_results.py`) binds `protected_reference` by checking only
  that the named protected object exists and its digest matches. It does not confirm the object is a
  `ProtectedReferenceCatalog`, does not check that it belongs to the evaluated package, and does not call
  `verify_protected_reference`. The catalog sha256 is a valid binding.
- Producer-side checks show the TRUTH files match what the producer runs recorded. They do not authenticate who ran the producers.
- Filesystem ACLs on `protected/` are not provisioned by this step. The owner must provision evaluator access separately.
