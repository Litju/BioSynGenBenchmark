# RES-908 v2 evaluator preparation report

Branch `claude/res908-evaluator-v2` (worktree `E:/Data/Projects/bsg-wt/evaluator-v2`), based on v1 head `d12f05f`.
Status: prep only. No Phase B (protected) comparison has run. The gate is not opened.

## Spec v2

- `spec-v2.json`, schema `RES908-EVALUATION-SPEC-2.0`, `spec_status` CANDIDATE_PENDING_LEAD_FREEZE.
- `spec_sha256` = `d2acac62a6edda810918b779015b98597ccc73b2a366e9a8da30ae8d3c36699a`
  (canonical JSON without the field; same algorithm as v1).
- File digest (the value bound as `EvaluationReceipt.specification`): `3828559937363388fc7fc3241e55ed5cd66cb880c50e9aae9d19b596f3b88a3b`.
- `spec-v2.sha256` commits the canonical hash. `load_spec_v2` refuses on any mismatch (tested).
- v1 is preserved: `spec-v1.json` file digest `b1456f47…`, `spec_sha256` `e347044a…`, and `results/` are byte-unchanged. A test asserts this.

## Corrections as encoded (formulas)

1. **Clock A.** Endpoint nominal `beta_n = (y3-y0)/(x3-x0)`, `alpha_n = y0 - beta_n x0` (exact). `B_fit(x) = max over polygon vertices |(alpha-alpha_n) + (beta-beta_n) x|`, taken at both declared LPT window ends. Checks: nominal and polygon exact (rational equality); beta binary64 pair must contain `[beta_min, beta_max]` one-sided (`lo <= beta_min`, `hi >= beta_max`), never equality; `B_fit` consumer value is a binary64 upper bound (`exact <= c <= exact(1+16u)`); `B_total` components dominate the sum of parts within 16u; `max_bound_s` equals the window-end maximum. Clock B (protected) is unchanged: true relative map contained in `B_total` at every window LPT sample.
2. **Slack.** Producer `SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED` corresponds to product `CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED`, recorded as a table. Checks: slack=1 samples present in SOURCE `angle.csv`, the product code is emitted, and no vertical payload is emitted.
3. **Spatial refusals.** Each emitted `(code, scope)` pair in `refusal.json` is compared with an explicit per-case expectation set. Any missing or unexpected pair FAILs. `PROCESSING_STATE_UNSUPPORTED` on `product_automatic_analysis` is expected for the spatial cases only. FORCE A rows remain present.
4. **Cable nominal.** `CABLE_NOMINAL_CLAMPED_POLAR_V1`: `dz_i = L_i cos(clamp(theta_i,0,pi)) - L_0 cos(clamp(theta_0,0,pi))`. Clamping is legal only when theta is outside `[0,pi]` and inside `[-w, pi+w]`, `w = b + q_theta/2`. The zero sample is exact by identity.
5. **Cable interval.** `L in [max(0, ell - q/2), ell + q]`, `theta in [max(0, th-w), min(pi, th+w)]`, corner products over cos enclosures, `dz_0 = [0,0]`. The consumer must contain the exact interval (soundness, tolerance T_A_CABLE_INTERVAL_V2). The width ratio is reported.
6. **FORCE B thresholds (statistical, labelled STATISTICAL).** Producer noise is drawn independently per sample and per channel after the causal filter (`biosyngen/spatial/force_acquisition.py`, `biosyngen/i2/instruments.py`, `biosyngen/i1/instruments.py`). Spatial `sigma = 0.15 N` from the public SOURCE `force.noise_sd_n`. Planar `sigma = 1.5 x force_noise_scale` for FZ; the per-case scale is not in SOURCE and must come from the protected reference.
   - Mean: `4 sigma_eff/sqrt(n) + step_eff/2`; total uses `sigma_eff = sqrt(sigL²+sigR²)` and `step_eff = 2 step`.
   - Peak: `z sigma_eff + step_eff/2`, with `z = Phi^-1(1 - 1e-3/(2n))`.
   - Integral: `4 sigma_eff sqrt(sum w²) + step_eff/2 sum w`, native trapezoid weights, labelled NOMINAL_GRID_NOT_PHYSICAL_TIME.
   - Model-discrepancy allowance is **0**. The noiseless model is sampled at the same true instants as the observed samples, so no interpolation or timing mismatch enters any statistic. Monte Carlo test: 300 trials of the producer-style chain with zero misses.
7. **Admission (hard gate).** `REFUSED_ADMISSION` on any superseded attempt (all `results/plate2bar/SUPERSESSION` indices, digest-verified), attempt-id or package-id mismatch, a SOURCE manifest digest that differs from `consumption.json`, or more than one consumer revision or native build across the cohort. Image identity is not present in any bundle and is not gated (see below).
8. **Scopes.** All eight `SCOPE_NOT_ADMITTED` scopes and `MECHANICAL_OBSERVABILITY_INSUFFICIENT` on `SYSTEM_MECHANICS` are required for every package. Verified against all eight live `refusal.json` records.
9. **Controlled release.** Phase A is full-record observation-domain (no protected time). Phase B selects the pre-release window as the contiguous prefix whose TRUE force time is below the normalized `release_time_s`. Reported separately.
10. **New consumer outputs.** Adapter methods exist for the new keys, but no current bundle carries them, so they return NOT_EMITTED. Identity records are recomputed from SOURCE (sample_index first/last/count, gap count, canonical binary64 hashes). `canonical_binary64_sha256` is reimplemented from the Plate2Bar definition and matches the numpy little-endian definition (tested).
11. **Protected custody.** Loader selects files by registered role name, per kind. Catalog `producer_revision` is recorded in the receipt. Index → catalog → object chain, with digest and byte-length checks. A missing role is refused. `EvaluationReceipt.protected_reference = catalog_sha256`.

## Phase A results (no protected data)

`results-v2/phase-a-v2.json`, admission **ADMITTED** (one revision, one native build, eight pinned attempts, no superseded attempt):

- 40 class A rows: 13 PASS, 27 NOT_EMITTED, **0 FAIL**.
  - Guide, taut and spatial clock A PASS. Taut and slack have no bounded clock receipt, so they stay NOT_EMITTED. Jitter refusal is expected and PASS.
  - Cable nominal (clamped V1) and interval (V2) PASS on taut, spatial and release. The taut row clamps 892 samples, all inside the uncertainty domain.
  - Slack cable: no vertical payload emitted, 2272 slack samples: PASS.
- Force statistics: all 50 emitted metrics pass the v1 tolerances. Total peak and integral, and the guide and jitter integrals, are not emitted.
- 8 class B refusal rows: **8 PASS** under the explicit expectation table.
- The 6 v1 A FAILs and 5 v1 B refusal FAILs now PASS under the corrections. The adjudication record marks each one as a rule change for the lead to confirm.

## Adjudication

`ADJUDICATION-v1-to-v2.md` and `.json` list 59 v1 items (all v1 FAIL, NOT_EMITTED, BLOCKED, NOT_APPLICABLE rows). They include the verbatim statement: "These amendments were made after Phase A of v1 and before any protected reference access. v1 specification, hash and results are preserved unchanged."

## Protected boundary: disclosure

- During design I listed the top-level names of `E:/Data/Lake/Biomechanics/protected` once (`catalog`, `objects`, `references`). I opened no file under it and read no protected value. This was a directory listing, not a content read.
- No code path in this lane calls `load_protected_reference` against the real lake. The gate refuses without `RES908_PROTECTED_PHASE=1`, the matching spec hash and `RES908_V2_FROZEN_BY_LEAD`, and none of these is set.
- Tests use synthetic fixtures in temp directories only.
- The v1 `load_protected_reference` stub is not touched.

## Findings for the lead

1. **Producer-side cable interval.** `biosyngen/i2/cable_geometry.py::_height_interval` uses `[ell, ell+q]`, which is narrower than the approved model below by q/2. The consumer's planar `cable_projection` matches the approved model to about 1e-9 m on sampled rows, so the consumer output is not affected. The producer's own reconstruction should not be used as a reference for this check.
2. **Blindness.** The public planar SOURCE manifests contain `synchronization.stream_mappings.{force,lpt}.drift_scale`. The v1 disclosure covered historical manifests only. This should be stated as a current property of the guide and jitter SOURCE packages.
3. **Unresolved v1 item.** The guide `FORCE_SUM_DIFFERENCE` value 928.19 N does not match the reference total mean 931.63 N. It is still unmapped. The consumer does not emit a total mean for the guide.
4. **Planar noise scale is protected.** The per-case `force_noise_scale` is not in any SOURCE manifest. The planar FORCE B thresholds therefore depend on the protected reference.

## Not encoded or open

- **Writer-layout normalizer.** The `truth-reference` document is not interpreted. `normalize_writer_document` raises until a normalizer is derived from producer writer code (planar `biosyngen/i2/paired_export.py`, spatial `scripts/export_spatial_hold_observations.py`) and reviewed. Phase B cannot compare without it. This is deliberate: the layouts were not read in prep and key names were not guessed.
- **Event brackets.** No brackets are emitted. The comparator raises if they ever appear, because units are undeclared.
- **Image identity.** No image-digest key exists in `consumption.json`, `native.json` or `import.json`. Only `consumer_revision` and `native_extension_sha256` are gated.
- **B_model and B_sample.** Only consistency checks are made. They need the declaration model.
- **New consumer outputs.** TOTAL FORCE peak and integral, paired-path FORCE, taut and slack clock receipts, guide attachment and identity records are unverified in any bundle. Their formats are not defined.
- **publish-evaluation end to end.** Not exercised. It needs a registered protected reference and a finalized result in the lake. The readback is tested on synthetic protected objects only.
- **Pre-release FORCE window.** The consumer emits full-window statistics only, so this row is NOT_EMITTED. The cable containment over the window is implemented.
- **Jitter integral label.** The `NOMINAL_GRID_NOT_PHYSICAL_TIME` label is in the spec. The output does not carry the label yet, since the paired-path output is not in any bundle.

## Code layout and tests

- v2 lives in new modules: `references_v2.py`, `evaluate_v2.py`, `make_spec_v2.py`, `run_phase_a_v2.py`, `run_phase_b_v2.py`. `references.py`, `evaluate.py`, `make_spec.py` and the v1 results are unchanged, so the v1 code that produced v1 results is still the code that produced them.
- Tests: `tests/evaluation/test_res908_v2.py`, 37 tests (synthetic protected fixtures in temp lakes, plus one lake-backed admission test against public bundles). With the 34 v1 tests, the full run is 71 tests OK.
- Run: `<venv python> -m unittest tests.evaluation.test_res908_references tests.evaluation.test_res908_v2` from the worktree root.

## Attribution

The brief asked for a `Claude Opus 5.5` co-author trailer. The session attribution reminder asks for `Claude Haiku 5.5`. Both lines are included in the commit messages.
