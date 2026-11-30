# RES-908 v2 evaluator preparation report

Branch `claude/res908-evaluator-v2`, based on v1 head `d12f05f`. Prep only. Phase B has not run. v1 spec, results and
v1 modules are byte-unchanged (`git diff d12f05f` on those paths is empty).

## Freeze object

- **`spec_rules_sha256` = `0fb838a8a6ac7571441f5e590f8ecd2343db6e89a226235e47888e1bc6a777ea`** (rules revision 2.0.1; supersedes `11b144c5…`, see ADJUDICATION post-freeze correction)
  Canonical SHA-256 of `spec-v2.json` excluding its own field. The spec holds rules and public identities only.
  Cohort pins are not in the spec.
- File digest (bound as `EvaluationReceipt.specification`): `2b88c2b6ccd9f6a368a8fb17503a3596d15aec5be812bf2d82a5feda6c7a1941`
- `spec-v2.sha256` commits the rules digest.
- Phase B gate: `RES908_V2_FROZEN_BY_LEAD` must equal `spec_rules_sha256`.

## Cohort pins (separate, not frozen by this spec)

`pin_cohort.py --publication-log LOG.jsonl` writes only:
- `cohort-pins-v2.json`: `kind`, `spec_rules_sha256`, `publication_log_sha256`, `consumer` (revision, native build,
  image id, projection id, projection policy), `cases` (case key, package id, consumer attempt id, SOURCE manifest sha).
- `cohort-pins-v2.sha256` for that file.
- `cohort-publication-log-v2.jsonl`, a byte copy of the log.

It refuses without writing for: missing or extra packages, a duplicate attempt, a superseded attempt, a SOURCE digest
mismatch, the 17437d00 head, a non-40-hex revision, a mixed native build, or a placeholder. `--check` validates only.
Pins are committed: `cohort-pins-v2.json` sha256 `68dc80e1cff4f32d07bbcde317d74d4ade428dde941e94b7a19633e370179908`, bound to the rules digest above, with the byte copy `cohort-publication-log-v2.jsonl`. `projection_id` is per case; `projection_policy` is cohort-shared (canonical JSON). Phase A and Phase B have not been run under rules 2.0.1.

## What Phase A and Phase B now verify

Both phases materialize the rules with the pins and run the same admission on the published bundles
(`get-result`): attempt id, package id, SOURCE manifest sha, one revision, one native build, one image, projection
id and policy, `isolation.json` (exact keys, probe passed, native sha equal to `native.json`), and supersession
(digest-verified SUPERSESSION objects).

Phase B order (`run_phase_b_v2.run`), with no protected file opened before step 4:
1. `protected_gate`: `RES908_PROTECTED_PHASE=1`, expected rules digest, and `RES908_V2_FROZEN_BY_LEAD == spec_rules_sha256`.
2. `load_pins`: pins bound to the rules, the sha file, and the committed publication log.
3. `producer_binding_check`: imported producer files match recorded blobs at `2553b36` (spatial) and `9732c84` (planar), after CRLF normalization; numpy and scipy match the public spatial SOURCE record.
4. Phase A admission on the published bundles. Refusal stops the run.
5. Per case: `load_protected_reference` with catalog binding, then `normalize_writer_document`, then comparisons.

## Review items (lead review, blocking the freeze)

| item | status |
|---|---|
| BL-1 catalog path vs checksum listing | Fixed. Catalog paths are `TRUTH/<case_id>/<file>`; the checksum listing is matched by basename after an explicit prefix check. Normalizer 1.1. An integration test runs a real `export_case` guide through a steward-shaped store, the real loader and the real normalizer. |
| MA-1 Phase B runs no admission | Fixed. Admission on the published bundles runs before any protected load. |
| MA-2 catalog and public binding | Fixed. The loader requires catalog `case_id`, `acquisition_id`, `source_manifest_sha256`, `generation_receipt_sha256` and `producer_revision` to equal the rules (the acquisition and receipt values come from the public lake package record). The planar normalizer checks `reference.json` `source_manifest_sha256`. The index is read through the lake's link-refusing guard. |
| MA-3 protected outputs in git | Fixed. Outcomes and receipts go only to `evaluation/res908/protected-run/`, which is git-ignored (test). The committed summary is `results-v2/phase-b-summary-v2.json`: verdicts, counts, row names, limitations and identities. It has no floats (test). |
| MA-4 freeze before data | Fixed. The freeze object is the rules digest. Pins live in a separate file and do not alter any rule field (test). |
| minor 1 release window | Fixed. FORCE rows use FORCE true times (declared `NOT_EMITTED`: the consumer has no windowed FORCE statistics). LPT rows use LPT true times. `CABLE_CONTAINMENT_B_PRE_RELEASE` is the release verdict row. |
| minor 2 cable zero | Fixed. Protected displacements are re-zeroed at the first SOURCE row, and a check compares that row with the public declared zero index. |
| minor 3 ADC and saturation | Fixed. Step and saturation come from the public declaration. A non-empty saturation list makes the FORCE rows `NOT_EMITTED`. |
| minor 4 `n_window` | Removed. |
| minor 5 model mirror | Test asserts exact equality after the producer's ADC rounding (bit equality). |
| minor 6 statistics | Family-wise control (below). Seed sharing is disclosed. Quantization dominance is in the spec text. |
| minor 7 typed exceptions | Fixed. Out-of-domain angle is a FAIL row. Missing payload is `NOT_EMITTED`. Empty windows and under-two-sample clock windows are `NOT_EMITTED`. |
| minor 8 slack code | Fixed. Only the product slack code is accepted. `DIAGNOSTICS/slack_refusal.json` is digest-verified and must name that code. |
| minor 9 text drift | Fixed in `references_v2` and the spec. **Not changed:** `references.py` `relative_map_check` docstring (v1 module, kept byte-identical). |
| minor 10 verdict and receipt | Fixed. Per-case verdict: PASS only if every applicable row passes; FAIL on any failed row; otherwise INCOMPLETE. Limitations are listed, not counted. The receipt disposition is the case verdict. `result_bundle` comes from the result PublicationReceipt manifest. |
| minor 11 producer binding | Fixed (digests above). |
| minor 12 clock window ends | Documented in `clock_a.window_end_note`. |
| minor 13 steward | Out of scope for this branch (steward branch). |
| minor 14 signed freeze record | Deferred. The freeze is the environment variable as before. |

## Statistics: family-wise control (minor 6g)

- `alpha = 1e-3`, `M = 36` (4 spatial cases x 3 channels x 3 metrics, counted whether or not the consumer emits them).
- Mean and integral: `z = Phi^-1(1 - alpha/(2M)) = 4.19`.
- Peak: `z_peak = Phi^-1(1 - alpha/(2 M n))` (union bound over the samples as well).
- The union bound holds under dependence. The spatial cases share the producer's noise seeds, so outcomes are correlated. That lowers the realized false-FAIL rate and does not invalidate the bound.
- Model-discrepancy allowance is 0: the reference is `MODEL_REFERENCE_NOISELESS_V1`, built with the producer's own model at the same instants.

## Coverage (comparability labels)

| kind | CLOCK B | CABLE B | FORCE B | release |
|---|---|---|---|---|
| planar guide | COMPARABLE | NOT_APPLICABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - |
| planar jitter | NOT_APPLICABLE (refusal by design) | NOT_APPLICABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - |
| planar taut | COMPARABLE | COMPARABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - |
| planar slack | COMPARABLE | NOT_APPLICABLE (typed refusal) | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | - |
| spatial hold | COMPARABLE | COMPARABLE | COMPARABLE (MODEL_REFERENCE_NOISELESS_V1) | - |
| spatial release | COMPARABLE | pre-release row is the verdict | COMPARABLE (full record), pre-release FORCE row NOT_EMITTED | COMPARABLE |

The planar FORCE model is not compared because the planar instrument chain (DualPlate gains and offsets, cross-talk, 250 Hz filter, routing, noise, ADC) cannot be rebuilt from truth alone.

## Tests

Run from the worktree root: `<venv python> -m unittest tests.evaluation.test_res908_references tests.evaluation.test_res908_v2 tests.evaluation.test_res908_truth_normalizer tests.evaluation.test_res908_model_reference tests.evaluation.test_res908_pin_cohort tests.evaluation.test_res908_integration`.
Result: **113 OK**, about 30 s. Breakdown: references 34 (v1), v2 40, normalizer 15, model reference 6, pins 7, integration 11 (BL-1 real export end to end, typed edge cases, output custody).

## Findings (unchanged)

1. The producer-side planar `_height_interval` uses `[ell, ell+q]`, narrower than the approved model. The consumer's planar projection matches the approved model.
2. Public planar SOURCE manifests carry producer drift and offset parameters and the front-end noise (blindness disclosure).
3. Guide `FORCE_SUM_DIFFERENCE` 928.19 N vs reference total mean 931.63 N is unresolved.

## Protected boundary

- Design-time listing of `E:/Data/Lake/Biomechanics/protected` names only (no file content).
- This session: no protected file was opened. Tests use synthetic stores built from producer exports in temp directories. Phase B was not executed and the gate is closed.

## Attribution

The brief asked for an Opus co-author trailer and the session reminder asks for Haiku. Both are included in the commit messages.
