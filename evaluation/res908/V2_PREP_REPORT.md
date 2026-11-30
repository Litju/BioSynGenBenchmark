# RES-908 v2 evaluator preparation report

Branch `claude/res908-evaluator-v2`, based on v1 head `d12f05f`. Prep only. Phase B has not run; the protected gate is closed.

## Current state

- **Phase A admission: REFUSED_ADMISSION for all eight cases.** No public bundle carries `isolation.json`, which the spec now requires (`isolation.json absent`). Observation rows are withheld. The rows computed before this requirement (commit `d76a7eb`) are not admitted.
- Class B protected comparisons: defined, tested on producer-shaped synthetic inputs, not executed.

## Spec v2

- `spec-v2.json`, schema `RES908-EVALUATION-SPEC-2.0`.
- `spec_sha256` = `637254647327fa9c14c2391d32eb54c856cf677dce5e7ae66fea061f4cfe6fd8`
- File digest (bound as `EvaluationReceipt.specification`): `265bfbef37c0beb3426853ad5beed5af084703974c3194a2a289af7c4f02eef5`
- `spec-v2.sha256` commits the canonical hash. The loader refuses any mismatch.
- v1 unchanged: file digest `b1456f47…`, `spec_sha256` `e347044a…`, `results/` and `references.py`/`evaluate.py` byte-identical.

## Truth-reference normalizer

`truth_normalizer.py`, `RES908-TRUTH-NORMALIZER` version `1.0`. Bound into the spec as `protected_custody.normalizer` with `writer_code_refs` (file:line) and the comparability table.

Every key name and formula comes from the producer writer code:

- **Planar** (`biosyngen/i2/paired_export.py:318-325`): `clocks.{force,lpt}` (DeviceClock: offset_s, drift_ppm, sample_period_s, jitter_sd_s; rate `1 + drift_ppm·1e-6`, `i1/instruments.py:53-64`), `physics_times_s`, `lpt_true_sample_times_s`, `force_true_sample_times_s`.
  - Taut/slack cable reference: `attachment_vertical_m` (`paired_export.py:162`, world z over `world.states()`). Interpolated at the LPT true times and made relative to observed sample 0. The anchor cancels in the difference.
  - Guide: `events` (`:115`), `attachment_vertical_m` as guide displacement (`:116`).
- **Spatial** (`scripts/export_spatial_hold_observations.py:116-128`): `force_clock`, `lpt_clock`, `lpt_true_times_s`, `force_true_times_s`, `frames`, `controls.release_at_s` (`:63`), gzip `mtime=0`, checksum line `sha  reference.json.gz`. The attachment point is `origin + R·local − anchor`, using `attachment_local_m` and `anchor_world_m` from the SOURCE manifest, which is bound by `source_manifest_sha256` and checked by digest.
- **Checksums:** every truth role present in the catalog must match its `truth-checksums` line (name and digest). Tamper is refused.
- **Index alignment:** all truth arrays are indexed by the producer's native sample index. Cable containment is indexed by the SOURCE `sample_index`, because SOURCE rows can be cropped.

### Coverage by package kind

| kind | CLOCK_CONTAINMENT_B | CABLE_CONTAINMENT_B | FORCE_STATS_B_MODEL | EVENT_BRACKET_B | RELEASE_WINDOW_B |
|---|---|---|---|---|---|
| PLANAR_CONSTRAINED_GUIDE | COMPARABLE | NOT_APPLICABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | COMPARABLE (guide events written; consumer emits none) | - |
| PLANAR_CONSTRAINED_GUIDE_JITTER | COMPARABLE (consumer refuses, so NOT_APPLICABLE in practice) | NOT_APPLICABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | COMPARABLE (events written; none emitted) | - |
| PLANAR_CABLE_TAUT | COMPARABLE | COMPARABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | NOT_WRITTEN (model_events not normalized) | - |
| PLANAR_CABLE_SLACK | COMPARABLE | NOT_APPLICABLE (typed refusal) | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | NOT_WRITTEN | - |
| SPATIAL_HOLD | COMPARABLE | COMPARABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | NOT_APPLICABLE | - |
| SPATIAL_RELEASE | COMPARABLE | COMPARABLE | MODEL_DOMAIN_MISMATCH_NOT_COMPARED | NOT_APPLICABLE | COMPARABLE (`release_at_s`, pre-release prefix by true time) |

**Force model is not comparable for any kind.** Neither writer stores a noiseless filtered model at the sample instants. The planar reference holds only true sample times, and the spatial reference holds latent per-frame loads and routing. Comparing those with filtered, binned observations would be a domain mismatch, so the spec label is `MODEL_DOMAIN_MISMATCH_NOT_COMPARED`. The statistical FORCE thresholds remain defined in `references_v2` but are not applied.

### Tests

`tests/evaluation/test_res908_truth_normalizer.py`, 10 tests:
- The planar **guide** and **back-squat cable** references are produced by the producer's own `export_case` in a temp directory, then normalized. Clock offsets, rates, event instants, the zero sample and checksum integrity are checked.
- The **spatial** layout is built per `export_spatial_hold_observations.py`, because MuJoCo is not run. A key-literal guard binds every normalizer key to the writer source text.
- Negative cases: checksum tamper, missing role, manifest digest mismatch, release case without a release control.

## Admission and isolation (requirement b)

Each bundle must carry `isolation.json` with exactly `image_id, docker_argv_sha256, probe_summary_sha256, probe_passed, native_extension_sha256, projection_id, projection_policy`. Admission fails if the file is absent, the keys differ, `probe_passed` is not true, any field is null, the isolation native sha differs from `native.json`, or `image_id`/`projection_id`/`projection_policy` differ across the cohort. Tested with synthetic records; the public bundles are refused.

## Blindness disclosure (requirement a)

The public SOURCE manifests of the planar packages contain producer drift and offset parameters (`synchronization.stream_mappings.{force,lpt}.offset_s` and `drift_scale`). The planar `operator_notes` also contain the front-end `noise_sd` and filter cutoff (`paired_export.py:291`). Per the lead, the consumer does not see these after projection 1.2, but they remain in the public packages. The guide clock B comparison is therefore not blind.

## Findings

1. **Planar noise is public.** The front-end noise SD is in the SOURCE `operator_notes`. The earlier spec note that it needed a protected scale was wrong and is corrected.
2. **Producer planar interval.** `biosyngen/i2/cable_geometry.py::_height_interval` uses `[ℓ, ℓ+q]`, narrower than the approved model by q/2. The consumer's cable projection matches the approved model (earlier Phase A rows, commit `d76a7eb`).
3. **Planar taut protocol.** The test uses the `back_squat` writer as the cable producer. The protocol that generated `bd2bd8c0` is not confirmed from its SOURCE in this lane. The normalizer depends only on the cable reference layout, so the kind mapping still needs confirming.
4. **Guide total mean.** `FORCE_SUM_DIFFERENCE` 928.19 N vs reference total mean 931.63 N is unresolved.

## Not encoded or open

- Event bracket units are undeclared. The comparator raises if brackets are ever emitted.
- Taut and slack `model_events` are not normalized, since no consumer brackets exist.
- Image identity: no image digest key exists in current bundles; `image_id` is now required in `isolation.json`.
- New consumer outputs (total FORCE peak and integral, paired FORCE, taut and slack clock receipts, guide attachment, identity records) have no bundle yet. Adapter methods return NOT_EMITTED.
- `publish-evaluation` end to end: needs a registered reference and a finalized result. Readback is tested on synthetic objects only.
- The spatial FORCE model would need a noiseless re-run of the producer acquisition chain. It is not written, so it is not reconstructed here.

## Protected boundary

- During design I listed the top-level names of `E:/Data/Lake/Biomechanics/protected` once (`catalog`, `objects`, `references`). I opened no file under it and read no protected value.
- In this session the normalizer was derived from producer writer code only. Phase B was not run. The gate requires `RES908_PROTECTED_PHASE=1`, the matching spec hash and `RES908_V2_FROZEN_BY_LEAD`, and none is set.

## Tests and commands

- All evaluation tests: `<venv python> -m unittest tests.evaluation.test_res908_references tests.evaluation.test_res908_v2 tests.evaluation.test_res908_truth_normalizer` (from the worktree root). Result: 81 OK, about 26 s.

## Attribution

The brief asked for an Opus co-author trailer and the session reminder asks for Haiku. Both are included.
