# RES-908 trusted reference steward: protected registration report

Scope: copy the exact bytes of the existing, pinned producer TRUTH files into the lake protected
zone (`E:/Data/Lake/Biomechanics/protected`). No reference was regenerated, modified or re-derived.
This report records digests, paths, roles and byte counts only. No protected numeric content was
read into output, logs or messages.

Tool: `scripts/register_protected_reference.py` (commit `713a5e3`).
Tests: `tests/lake/test_protected_reference.py` (9 synthetic tests, all pass; the existing
`tests/test_biomechanics_lake.py` also passes, 18 tests in total).

## Result

| Package | Case | Producer revision | Catalog sha256 | Files | Status |
| --- | --- | --- | --- | --- | --- |
| `ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e` | `nominal_0p3s_red_window` | `2553b36f38bad7307d429d58950b7c6ee61a3afc` | `1737e73e77d8ce9b51985a1333c804a8ca4d2573e4b7c9d109b9f10cc0aa345a` | 2 | REGISTERED, VERIFIED |
| `bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6` | `bar_push_40N_50ms` | `2553b36f38bad7307d429d58950b7c6ee61a3afc` | `7eb04fa67a8e84000afd41a8c226bca75cd870c656c08508b44b16a1b5f353fd` | 2 | REGISTERED, VERIFIED |
| `19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45` | `pelvis_push_60N_100ms` | `2553b36f38bad7307d429d58950b7c6ee61a3afc` | `7dded004ab7944314b3ada90d5ccdcda5330556da2ed347435bffb5f316ec3af` | 2 | REGISTERED, VERIFIED |
| `02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508` | `finger_release_at_1s` (release case) | `2553b36f38bad7307d429d58950b7c6ee61a3afc` | `b8b913900743e1d5c7c9b62b002a73f22fb0e6b07b7af27b3e8280e37d619db4` | 2 | REGISTERED, VERIFIED |
| `827b4359c72a4b01cb30eac6e8edc7767d74ff3e71ed347caa543bdb8df68c98` (guide) | `trial-00000524-0000` | recorded `9732c84e1737e5e52ec436799a31c439324770e0` | none | 0 | REFUSED: PRODUCER_REVISION_MISMATCH |
| `9f0b6d0a1237b57d5195f7db372db4e236a2e692cb53b5cccae951e29e5b9c9b` (jitter) | `trial-00000524-0002` | recorded `9732c84e1737e5e52ec436799a31c439324770e0` | none | 0 | REFUSED: PRODUCER_REVISION_MISMATCH |
| `bd2bd8c0561b95b7ee6654dfff93bdaa347d0dbff0e5de9cd71e91d589668cf4` (taut) | `trial-00000524-0001` | recorded `9732c84e1737e5e52ec436799a31c439324770e0` | none | 0 | REFUSED: PRODUCER_REVISION_MISMATCH |
| `bce24d2c4bfd046933d6f51435e0c702034054a63f47c6f46d109a3b49e8d3c6` (slack) | `trial-00000525-0000` | recorded `9732c84e1737e5e52ec436799a31c439324770e0` | none | 0 | REFUSED: PRODUCER_REVISION_MISMATCH |

Index files (one per registered package, `protected/references/<package_id>.json`, 199 bytes each):
- `E:/Data/Lake/Biomechanics/protected/references/ea5349b737029766bcb1d3f04b73282d2c7ad1f2233b9dab0f7cacd49010a51e.json`
- `E:/Data/Lake/Biomechanics/protected/references/bff17ec38dc1c049514860a879c88c800c4bde93625b5e7bed184c4b95e2abc6.json`
- `E:/Data/Lake/Biomechanics/protected/references/19759f46e6ce60f4b75e84d10a7b2fccabb830a2f339f891a16ef36d9e537d45.json`
- `E:/Data/Lake/Biomechanics/protected/references/02b17a33c1cc610eb6ed2a32ce74499428831bc41573a8a1798c157e9e8c7508.json`

Protected zone after registration: 12 content-addressed objects (8 TRUTH files, 4 catalogs) under
`protected/objects/sha256/<hh>/<sha>`, plus the 4 index files. No staging leftovers, no links.
Re-running `register` returns `EXISTS` for every object and index. `verify` re-hashes every object
and returns `VERIFIED_PROTECTED_REFERENCE` for all four.

## Verification chain (RES-840 spatial hold, dataset `res840-spatial-hold` v1)

Each registered package passed this chain before any byte was copied:

1. Dataset membership: `lake.get_dataset` re-verified all four package declarations and their SOURCE objects.
2. Package identity: `source/packages/<id>.json` canonical digest equals `<id>`.
3. Generation receipt: `catalog/publications/<generation_receipt>.json` bound to the package; `acquisition_id` matches.
4. Producer revision: receipt `producer_commit` = `2553b36f38bad7307d429d58950b7c6ee61a3afc`, which is the RES-840 qualified replay named by the owner. Receipt `producer_tree` = `b1138dd2c684ae5ab436c4cf1628afe545930e03` = `git rev-parse 2553b36^{tree}`.
5. Replay run: `runs/i3/res840/working/lake-2553b36-20261128`. `summary.json` digest `039e5c13346f3b99f6759e1a8ac8019162e8281ae0a7346c99995065a4f33368` equals the receipt `configuration` field and the `execution_id` prefix (`res840-039e5c13346f3b99f6759e1a`). Its `source` commit and tree equal the receipt.
6. Replica inventory: replicas `a` and `b` have identical 37-file inventories. The digest of the `a` inventory equals the summary `inventory_sha256`, so the TRUTH files are covered by the producer's own replay inventory.
7. SOURCE manifest: `SOURCE/<case>/manifest.json` digest equals the package `SOURCE/manifest.json` artifact. `case_id` matches. `acquisition_id` = `res840-<case>-<manifest sha prefix 16>`.
8. Package artifacts: every SOURCE and DIAGNOSTICS artifact in the package equals the replica `a` file of the same path (digest and bytes).
9. TRUTH listing: `TRUTH/<case>/` contains exactly `reference.json.gz` and `checksums.sha256`. The checksum listing is exactly `<reference sha>  reference.json.gz`. Replica `b` has identical TRUTH bytes.
10. Run receipts: `verification-a.json` and `verification-b.json` are recorded in the catalog. Both digests are `62d2d91a3a0d2e401892b330f5483f97a83b97600ad500973a1d29d9460b7f97`.

Per-package values (digests and bytes only):

| Package case | SOURCE manifest sha256 | Generation receipt sha256 | Package file |
| --- | --- | --- | --- |
| `nominal_0p3s_red_window` | `1167f5981d1b2faa0c72c2eb8f707d2aec774c26aeb81b8e99b4fd4021186bb7` | `a79b6efb30b41eb0dbf5996e09a732865764e54bbc15763281c00e9c4e5a9018` | `ea5349b7...` |
| `bar_push_40N_50ms` | `0742e3adfafe8bce0993292fdf7d09c8f6333917de6db1378e08e070e0fa3102` | `a77a98587a9af991e07e22612065c176cd096f128171e255228ab87533d9cd59` | `bff17ec3...` |
| `pelvis_push_60N_100ms` | `144b527b3886cdd30ec7ce12e4d450c8d54974299a2ef83ef92dc33c22ebd2f9` | `e69af94de359ba5828da0739edc250fe97d573bc636708c1b139f144bec1577e` | `19759f46...` |
| `finger_release_at_1s` | `37b472a23787465a2d7eed7cc3e65563fca98816df05a4cadeed17d18b77042c` | `7a3c5ad9b09b8f01e1603af8cab65115df631340e45d30fcb4b01a658b451fbb` | `02b17a33...` |

### Per-file inventory (TRUTH, role / path / bytes / sha256)

| Package case | Role | Original relative path | Bytes | sha256 | Media type |
| --- | --- | --- | --- | --- | --- |
| `nominal_0p3s_red_window` | truth-checksums | `TRUTH/nominal_0p3s_red_window/checksums.sha256` | 84 | `a146feca0d76382cf3e4badd18bda8ff87d70982054d6b46cbdd8ed544c12422` | text/plain |
| `nominal_0p3s_red_window` | truth-reference | `TRUTH/nominal_0p3s_red_window/reference.json.gz` | 2619942 | `8de11ef8d5432a84767e1f80beed92e0c29dca2f155f5410d46c672ced711e15` | application/gzip |
| `bar_push_40N_50ms` | truth-checksums | `TRUTH/bar_push_40N_50ms/checksums.sha256` | 84 | `2d64f296ec853896d2e19a9c70ef44f8889872d9ca98f6b972e79e2595006108` | text/plain |
| `bar_push_40N_50ms` | truth-reference | `TRUTH/bar_push_40N_50ms/reference.json.gz` | 17177634 | `468b555d9ba30cf77656413188ba8ab4d04344ffa097594c7b8eaf32601246ea` | application/gzip |
| `pelvis_push_60N_100ms` | truth-checksums | `TRUTH/pelvis_push_60N_100ms/checksums.sha256` | 84 | `09b9af8822a1545b0031f86a6ae19e0d8053b193e800d248eed1b3a75a10d563` | text/plain |
| `pelvis_push_60N_100ms` | truth-reference | `TRUTH/pelvis_push_60N_100ms/reference.json.gz` | 17141234 | `61c19b4ceb129527bc35b514f04c82efc42b6aeaed4a26e64b6c89755edd9bfa` | application/gzip |
| `finger_release_at_1s` | truth-checksums | `TRUTH/finger_release_at_1s/checksums.sha256` | 84 | `23c5dd153370db2c77e1070f3b354d4dbc154af8bfb33caa2a18766c605cfa48` | text/plain |
| `finger_release_at_1s` | truth-reference | `TRUTH/finger_release_at_1s/reference.json.gz` | 16519367 | `515fda893e5aa9089e4dad90b64e7d079c482483dc8074e347fc778205438567` | application/gzip |

Each `reference.json.gz` is the only reference file the producer wrote for its case. No separate
static and dynamic reference files exist. Whether one gzip holds both was not checked, because it
would require reading protected content.

## Refused packages (RES-524 planar development and slack control)

All four were refused by the revision check (`PRODUCER_REVISION_MISMATCH`). The chain stopped there,
so no TRUTH file was copied and the RES-524 TRUTH layout was not verified.

- Required revision: `8c18d818d580cae81ce7104c52a0e4110fe64401` (owner rule).
- Recorded by every RES-524 receipt and execution (`lake-successor-20261128`, `slack-successor-20261128`): `9732c84e1737e5e52ec436799a31c439324770e0`, tree `16f4b8b62ccbc8da63d0ef7dbfce88a81ea90662`.
- `9732c84` is an ancestor of `8c18d818` (31 commits between them). They are not the same commit.

Decision for the owner: either (a) accept `9732c84` as the producer revision for these four packages,
which requires a RES-524 layout verifier (the tool currently refuses with `PRODUCER_LAYOUT_NOT_IMPLEMENTED`
after the revision check), or (b) keep them unregistered. Nothing was registered for them.

## Gaps and limits

- `publish_evaluation` (`biosyngen_benchmark/lake_results.py`) binds `protected_reference` by checking
  only that the named protected object exists and its digest matches. The catalog sha256 is therefore a
  valid binding. The check does not confirm the object is a `ProtectedReferenceCatalog`, does not check
  that it belongs to the evaluated package, and does not call `verify_protected_reference`.
- The producer-side checks prove the TRUTH files match what the producer run recorded (its replay
  summary and replica inventory). They do not authenticate who ran the producer.
- The summary digest `039e5c13...` was taken from the publication receipts' `configuration` field and
  checked against the file. It is the value the lake records, not an independently sourced trust anchor.
- Filesystem ACLs on `protected/` are not provisioned by this step. The owner must provision evaluator
  access separately.
