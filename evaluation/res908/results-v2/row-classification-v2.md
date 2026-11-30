# RES-908 v2 row classification (non-PASS rows of the 0fb838a8 run)

Scope: every non-PASS applicable row of the protected-run outcome (rules 2.0.1, `spec_rules_sha256` 0fb838a8a6ac7571441f5e590f8ecd2343db6e89a226235e47888e1bc6a777ea). The run before the fixes below produced 28 NOT_EMITTED rows and 1 FAIL row. Limitation labels (NOT_APPLICABLE, NOT_WRITTEN, MODEL_DOMAIN_MISMATCH_NOT_COMPARED) are rule-defined and are not classified here.

Classes (lead definition):
- **A**: the consumer genuinely does not emit the quantity. Verified by inspecting the published bundle artifacts.
- **B**: the evaluator code does not implement what the frozen rule states. Fixed here, one commit per rule, without changing any rule, tolerance or expected outcome.
- **C**: the frozen rule text is itself defective. Reported; not changed.

## Summary

| class | rows | quantities | status after this classification |
|---|---|---|---|
| A | 3 | EVENT_BRACKET_B x2 (guide, jitter); FORCE_STATS_B_PRE_RELEASE x1 (release) | remain NOT_EMITTED (correct) |
| B | 25 | OBSERVATION_IDENTITY_A x8; FORCE_SAMPLE_IDENTITY_A x8; LPT_SAMPLE_IDENTITY_A x8; GUIDE_ATTACHMENT_DISPLACEMENT_A x1 | implemented; PASS on all published records (read-only check, see Evidence) |
| C | 1 | SLACK_EVIDENCE_A (slack) FAIL | not changed; lead decision required |

## Table

| # | case(s) | row | run status | class | evidence in the published bundle | frozen-text quote | action |
|---|---|---|---|---|---|---|---|
| 1 | all 8 | OBSERVATION_IDENTITY_A | NOT_EMITTED | B | `observation_identity.json` present in all 8 bundles, schema P2B-OBSERVATION-IDENTITY-1.0, one stream record per FORCE, LPT (and ANGLE for cable/spatial) with sample_index first/last/count, gaps and canonical binary64 hashes | new_consumer_outputs.expected[4]: "observation identity records (A recomputed: sample_index first, last, count, gaps, canonical binary64 hashes of time and channel columns)"; tolerances.T_A_IDENTITY_RECORD: "sample_index first/last/count and gap count exact; canonical binary64 SHA-256 of time and channel columns exact" | implemented: `identity_rows` recomputes each stream from SOURCE (`references_v2.recomputed_stream_identity`) and compares |
| 2 | all 8 | FORCE_SAMPLE_IDENTITY_A | NOT_EMITTED | B (reading stated below) | no raw FORCE sample array in any bundle; the FORCE identity record carries canonical binary64 hashes of force_left_N, force_right_N and time_s | tolerances.T_A_SAMPLE: "exact equality of binary64 values parsed from the SOURCE CSV text" (applies to "A raw sample identity FORCE and LPT"); new_consumer_outputs.expected[4] as above | implemented as the value-column subset of the identity comparison. **Reading adopted:** the frozen text does not require raw arrays for this row; the identity hashes are the frozen output that carries the values. If the lead reads T_A_SAMPLE as requiring raw arrays, these 8 rows become class A and remain NOT_EMITTED (the code must then not change). |
| 3 | all 8 | LPT_SAMPLE_IDENTITY_A | NOT_EMITTED | B (same reading as row 2) | no raw LPT sample array; LPT identity record carries hashes of displacement_m and time_s | as row 2 | as row 2 |
| 4 | guide_827b4359 | GUIDE_ATTACHMENT_DISPLACEMENT_A | NOT_EMITTED | B | `guide_attachment_displacement.json`, kind GUIDE_ATTACHMENT_DISPLACEMENT, payload with `displacement_m` (4400 values) and `sample_index` | new_consumer_outputs.expected[3]: "guide attachment displacement d_i - d_0 (A exact)"; tolerances.T_A_GUIDE_ATTACHMENT: "|d_c - (d_src_i - d_src_0)| <= 4*u*(|d_src_i| + |d_src_0|)" | implemented: `guide_attachment_row` reads the artifact through a new adapter method and compares by sample index |
| 5 | guide_827b4359, jitter_9f0b6d0a | EVENT_BRACKET_B | NOT_EMITTED | **A** | no artifact of the 8 bundles contains the word "bracket" in any JSON text, and no key containing "event" or "bracket" in any bundle JSON (checked over all 8 bundles) | tolerances.T_B_EVENT: "NOT_EMITTED: bracket units are undeclared, so no comparison is defined"; v1 events_rule (superseded text, cited for the same meaning): "Absent brackets record NOT_EMITTED (neither PASS nor FAIL)." | none. The consumer emits no brackets. |
| 6 | release_02b17a33 | FORCE_STATS_B_PRE_RELEASE | NOT_EMITTED | **A** | `force_observation.json` results for the release case are all on window [0, 2000] (full record): SAMPLE_MEAN, OBSERVED_PEAK, DISTRIBUTION, OBSERVATION_DOMAIN_INTEGRAL, BILATERAL_OBSERVED_SUM, LEFT, RIGHT and TOTAL. `clock_window` is a full-record descriptor (record_sample_count 2001), not a pre-release statistic. | release_rows.force_row: "FORCE_STATS_B_PRE_RELEASE is NOT_EMITTED: the consumer emits full-window statistics only" | none. Matches the frozen rule. |
| 7 | slack_bce24d2c | SLACK_EVIDENCE_A | FAIL | **C** | `DIAGNOSTICS/slack_refusal.json` (195 bytes, digest verified) contains `{"refusal":"SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED","source_manifest_sha256":...,"status":"NOT_EVALUABLE_SLACK_CABLE_REFUSED"}`: the producer code. The product code CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED is emitted in `refusal.json` (refusal row correct, PASS). | cable.slack_refusal: "the product code CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED is the only accepted slack projection refusal; DIAGNOSTICS/slack_refusal.json is digest-verified and must name that code". refusal_table.slack_correspondence: producer_code "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED" <-> product_code "CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED". refusal_table.slack_check: "the public slack evidence must verify" (digest). | not changed. The two frozen clauses disagree: the correspondence table exists because the producer names its own code, but cable.slack_refusal requires the evidence file to name the product code. The code implements the literal clause (case-sensitive containment of the product code), which is the stated rule. Lead decision needed: amend the clause to "must name the producer code, which corresponds to the product code under refusal_table.slack_correspondence" in a new rules revision. |

## Evidence and checks

- **Bundle inventory (all 8 cases).** Searched every bundle JSON for "bracket" and for event-like keys: none. `observation_identity.json` is present in every bundle. `guide_attachment_displacement.json` is present in the guide bundle only. The cable and spatial bundles carry `cable_projection.json` and `analysis.json` with full-record arrays; no raw FORCE or LPT per-sample arrays were found in any bundle.
- **Read-only identity check against the published records (no Phase A or B run, nothing written).** After the class B fix, `identity_rows` on the eight published `observation_identity.json` records returned PASS for OBSERVATION_IDENTITY_A, FORCE_SAMPLE_IDENTITY_A and LPT_SAMPLE_IDENTITY_A in every case, and `guide_attachment_row` returned PASS for the guide. The check is also in `tests/evaluation/test_res908_identity.py::PublishedRecords`.
- **Synthetic tests** (`test_res908_identity.py`, 16 tests in total: 15 synthetic and 1 read-only check of the published records): recomputation, gap counting, boolean-flag hashing, tamper detection per column, missing-stream and absent-record behaviour, sample-count mismatch, guide tolerance in both directions, absolute-versus-relative displacement.

## What the class B fixes change

- Rows 1 to 4 move from NOT_EMITTED to PASS or FAIL. They are computed, not assumed, and the published records pass the recomputation.
- Rows 5 and 6 are unchanged.
- Row 7 is unchanged.
- The committed verdict files and the disposition matrix describe the **pre-fix** run and are now stale. They must be regenerated only after the lead decides how the 8 earlier evaluations are treated (see the publication semantics below).

## Lake publication identity semantics (read before any further run)

Read from `biosyngen_benchmark/lake_results.py::publish_evaluation` and `biosyngen_benchmark/lake.py::install` and `_write`:

1. **Identity key.** An evaluation is identified only by `EvaluationReceipt.execution_id`. The receipt path is `evaluations/protected/<execution_id>.json` (`final_path`); the receipt object is stored at `protected/objects/sha256/<hh>/<sha256 of the canonical receipt>`.
2. **What the receipt binds.** `result_bundle` must equal the canonical digest of the attempt's published bundle; `protected_reference` must exist as a protected object; `specification` and `outcomes` must equal the file-byte digests of the files supplied; those files are installed as protected objects under their own digests.
3. **Same execution id, different outcomes: refused.** `install` uses `os.link`; if the final path exists, it requires the existing file's fingerprint to equal the expected one, otherwise it raises `immutable collision`. A different outcomes file changes the receipt bytes (the receipt contains the outcomes digest), so re-publishing under an existing execution id with different outcomes is refused.
4. **Same execution id, identical content: accepted** (idempotent).
5. **Second evaluation for the same attempt with a different execution id: accepted.** `publish_evaluation` checks only that the result attempt is published and that the bindings hold. Nothing in the lake records one evaluation per attempt, and nothing supersedes an earlier evaluation. There is no delete or supersede operation for evaluations in `lake.py` or `lake_results.py`. The lake's SUPERSESSION index covers result bundles only.
6. **Current execution id scheme.** `res908v2-<case_key>-<first 12 hex of spec file sha256>`. It depends on the spec file and the case, not on the outcomes or the evaluator commit. Consequence: a re-run with the current spec file produces the same execution ids as the eight earlier evaluations. Their receipts were verified present (`res908v2-*-2b88c2b6ccd9.json`), so a re-run with different outcomes would be refused with `immutable collision` for every case, and nothing could be republished.
7. **What is therefore already in the lake.** Eight evaluations from the pre-fix run exist under the execution ids in item 6. They remain and cannot be superseded by the lake code. They record the pre-fix outcomes: FORCE statistics not emitted, identity rows NOT_EMITTED and the guide displacement not evaluated.

Decision required from the lead before any re-run:
- choose an execution id that includes the outcomes digest (or a run id), so a corrected run gets new immutable receipts;
- decide how the eight pre-fix receipts are labelled (they cannot be deleted or superseded by the current lake code; a documented supersession is needed);
- decide whether a second evaluation of the same attempt is allowed at all. The lake accepts it silently today.

No re-run has been made.

## Scope note (no action)

The jitter bundle also carries `guide_attachment_displacement.json`. The frozen case table scopes `GUIDE_ATTACHMENT_DISPLACEMENT_A` to `PLANAR_CONSTRAINED_GUIDE` only (v1 expected outcomes, carried into v2 by case kind), so jitter has no such row. The jitter bundle's artifact is not scored. Recorded as a scope observation for the lead.
