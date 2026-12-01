"""Build the RES-908 additive evaluator amendment 3 (frozen before any amended protected comparison runs).

Writes spec-v3-amendment.json and spec-v3-amendment.sha256 (canonical rules digest, excluding the digest field).
The v1 and v2 specifications, their pins, run outcomes, the slack post-evaluation correction and every published
receipt are preserved unchanged; this document only adds rows and states how they combine with the v2 rows.
"""

import hashlib
import json
from pathlib import Path

from . import evaluate as E

HERE = Path(__file__).resolve().parent
OUT = HERE / "spec-v3-amendment.json"
SHA = HERE / "spec-v3-amendment.sha256"

V2_RULES = "0fb838a8a6ac7571441f5e590f8ecd2343db6e89a226235e47888e1bc6a777ea"
V2_SPEC_FILE = "2b88c2b6ccd9f6a368a8fb17503a3596d15aec5be812bf2d82a5feda6c7a1941"

GUIDED_EVENTS_ALGORITHM = [
    "Input: SOURCE streams/lpt.csv rows (sample_index, time_s, displacement_m) in file order; encoder resolution q = "
    "operator_notes.lpt_encoder_resolution_m; rate = lpt_stream.timebase.nominal_sampling_rate_hz. Positions p are "
    "0-based row positions; reported identities are sample_index values at those positions.",
    "Admission: sample_index consecutive (else EVENT_GAP_IN_RECORD); times strictly increasing; R = round(0.5*rate); "
    "K = ceil(0.010*rate); N >= 2R + 4K.",
    "Rest windows: S = d[0:R], T = d[N-R:N]. p2pS = max(S)-min(S), p2pT likewise; both <= 2q (else refuse). "
    "midS = (max(S)+min(S))/2, midT likewise. thS = p2pS/2 + 2q, thT = p2pT/2 + 2q, thR = 2q.",
    "Crossing primitive C(v, thr, dir) over positions a..b: position p (a < p <= b) is a crossing when "
    "(FALLING) v[p-1] > thr and v[p] <= thr, or (RISING) v[p-1] < thr and v[p] >= thr.",
    "Onset: devS = d - midS. Over positions R-1..N-1 collect FALLING crossings at -thS (sign -1) and RISING crossings "
    "at +thS (sign +1); in increasing position order, the first crossing p whose K samples p..p+K-1 all satisfy "
    "devS <= -thS (sign -1) or devS >= thS (sign +1) is the onset crossing O with direction s; earlier crossings are "
    "rejected candidates. Observable crossing pair (O-1, O); declaration O+K-1; confirmation O..O+K-1. "
    "Mathematical bracket lower = R-1, upper = the smallest position p in R..O such that every position "
    "p..O satisfies |d[p]-midS| > p2pS/2 (start of the contiguous out-of-envelope run ending at O).",
    "Termination: devT = d - midT. Over positions O..N-1 collect crossings back inside: RISING at -thT if s = -1, "
    "FALLING at +thT if s = +1; keep those with p <= N-R; the last one is the termination crossing E (others are "
    "rejected as superseded). Every position E..N-R-1 must be strictly inside (devT > -thT for s=-1, < thT for s=+1). "
    "Observable pair (E-1, E); declaration E; confirmation E..N-R-1. Mathematical bracket lower = last position p in "
    "O..N-R-1 with |d[p]-midT| > p2pT/2, upper = N-R.",
    "Reversal: over positions O..E the extreme level X = min(d) if s = -1 else max(d); plateau = positions with "
    "d == X, must be contiguous [Pa, Pb]; d must be non-increasing on O..Pa and non-decreasing on Pb..E for s = -1 "
    "(mirror for s = +1), else refuse. Mathematical bracket lower = Pa-1, upper = Pb+1. Declaration: first crossing "
    "of (d - X) over positions Pb..N-1 at +thR RISING (s=-1) or -thR FALLING (s=+1) whose K samples stay beyond "
    "the threshold; declared at that crossing + K-1.",
]

SPEC = {
    "schema": "RES908-EVALUATION-AMENDMENT-3.0",
    "issue": "RES-908",
    "amends": {"rules_sha256": V2_RULES, "spec_file_sha256": V2_SPEC_FILE, "kind": "ADDITIVE_ROWS_ONLY"},
    "preserved_unchanged": [
        "spec-v1.json and its run outcomes", "spec-v2.json (rules 2.0.1) and cohort-pins-v2.json",
        "v2 run 1 and run 2 outcomes and EvaluationReceipts", "slack-correction-v1.json and its receipt",
        "evaluation-supersession-v2.json", "every consumer publication and supersession record"],
    "disclosure": {
        "corpus": "eight known manufactured development controls; not a blind benchmark, not population or "
                  "empirical validation; claim ceiling C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY",
        "timing_of_authoring": "written after the v1 and v2 runs; every v2 verdict and the identity of every "
                               "NOT_EMITTED and MODEL_DOMAIN_MISMATCH row were known when this amendment was written",
        "protected_access_before_freeze": "to decide reference sufficiency the lead read the STRUCTURE of the four "
            "planar protected catalogs (role names, JSON key names, support_intervals header, contact ids, row counts, "
            "impulse count, protocol name). No protected numeric value was compared with any consumer output, and no "
            "protected event time was used, before this document was frozen.",
        "detector_parameters": "fixed from the registered encoder resolution, a declared 0.5 s rest-window "
            "assumption and a declared 10 ms confirmation duration; never tuned on protected event times. The consumer "
            "unit tests use the analytic sin^4 guide family whose default parameters are public in the pinned "
            "producer code (paired_export.py:86-98); this is public information, not protected truth.",
        "shared_model_dependency": "the planar FORCE reference rebuilds the declared producer instrument model "
            "(independent code, shared model definition). Agreement verifies conformance to the declared "
            "manufactured model, not physical validity.",
    },
    "case_scope": {
        "guide_827b4359": "NEW consumer attempt (event contract); every v2 A and B row re-run on it plus amended rows",
        "jitter_9f0b6d0a": "NEW consumer attempt (event contract); every v2 A and B row re-run on it plus amended rows",
        "taut_bd2bd8c0": "existing v2 attempt; v2 run 2 rows carried; FORCE_STATS_B_MODEL replaced by the planar rows",
        "slack_bce24d2c": "existing v2 attempt; v2 run 2 rows carried with SLACK_EVIDENCE_A as corrected by "
                          "slack-correction-v1; FORCE_STATS_B_MODEL replaced by the planar rows",
        "release_02b17a33": "existing v2 attempt; v2 run 2 rows carried; FORCE_STATS_B_PRE_RELEASE replaced by the "
                            "evaluator-controlled window rows",
        "spatial_ea5349b7": "not amended; v2 run 2 verdict carried", "spatial_bff17ec3": "not amended",
        "spatial_19759f46": "not amended",
    },
    "admission": "per-case pins (attempt, consumer revision, native build, image, projection id, projection policy) "
                 "with the v2 per-case checks; no cohort-shared head is required across amended and carried cases; "
                 "a superseded attempt is refused",
    "rows": {
        "GUIDED_EVENTS_A": {
            "class": "A", "cases": ["guide_827b4359", "jitter_9f0b6d0a"],
            "reference": "independent evaluator re-implementation of guided_events_algorithm from public SOURCE",
            "tolerance": "T_A_EVENT_IDENTITY",
            "compared": "every emitted sample identity (observable pair, declaration, confirmation first and last, "
                        "bracket lower and upper, reversal plateau first and last), the direction, the rest-window "
                        "and confirmation counts, and the three thresholds",
        },
        "EVENT_BRACKET_B": {
            "class": "B", "cases": ["guide_827b4359", "jitter_9f0b6d0a"],
            "definitions": {
                "GUIDED_VERTICAL_MOVEMENT_ONSET_V1": "events.mathematical_motion_start_s",
                "GUIDED_VERTICAL_COORDINATE_REVERSAL_V1": "events.bottom_s",
                "GUIDED_VERTICAL_MOVEMENT_TERMINATION_V1": "events.motion_end_s"},
            "equivalence": "paired_export.py:89-115: motion(t) is constant for t <= baseline (last rest instant = "
                           "onset); bottom = baseline + tempo is the single minimum of z (u = 1/2); motion_end = "
                           "baseline + 2 tempo is the first instant from which z stays at rest",
            "coordinate_conversion": "a bracket boundary or declaration is a sample identity k of the LPT stream; its "
                                     "instant is the protected lpt_true_sample_times_s[k] (physics seconds). No clock "
                                     "map, no interpolation, no nominal label is used. Valid with jitter because "
                                     "containment needs only increasing true instants, which are checked.",
            "verdict_checks": [
                "EVENT_INSTANTS_MONOTONE: protected true instants of all LPT samples strictly increasing",
                "EVENT_UNIQUE: exactly one candidate per definition, in order onset, reversal, termination",
                "EVENT_CONTAINMENT: t(lower) <= t_ref <= t(upper) for each definition (exact, no allowance)",
                "EVENT_CAUSAL_DECLARATION: onset declaration t in (onset_ref, bottom_ref); reversal declaration t in "
                "(bottom_ref, end_ref); termination declaration t > bottom_ref (a termination declaration may "
                "precede the mathematical end; reported signed)"],
            "reported_not_verdict": ["declaration latency (t_decl - t_ref)", "observable crossing lag",
                                     "bracket width in samples and seconds", "rejected candidate count",
                                     "reversal bracket midpoint error"],
            "jitter_note": "the consumer asserts no physical-time accuracy for nominal labels; the evaluator states "
                           "none either; the comparison is in sample-identity coordinates",
        },
        "FORCE_STATS_B_MODEL_PLANAR": {
            "class": "B", "cases": ["guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0", "slack_bce24d2c"],
            "replaces_v2_row": "FORCE_STATS_B_MODEL (MODEL_DOMAIN_MISMATCH_NOT_COMPARED)",
            "reference": "PLANAR_MODEL_REFERENCE_NOISELESS_V1 (model_reference_planar.py) at protected true instants",
            "statistics": "consumer full-record mean, peak (max |x|) and trapezoid integral on the native timebase, per "
                          "plate and total, against the same statistics of the reference at the same samples",
            "sigma": "public FZ noise_sd per plate; total sigma = sqrt(sigma_L^2 + sigma_R^2), step 2*step",
            "tolerance": "T_B_FORCE_V3",
        },
        "PLANAR_REFERENCE_RESIDUAL_B": {
            "class": "B", "cases": ["guide_827b4359", "jitter_9f0b6d0a", "taut_bd2bd8c0", "slack_bce24d2c"],
            "meaning": "reference conformance: SOURCE FZ samples minus the reference, per plate; tests that the "
                       "reference reproduces the declared instrument up to its registered noise and ADC",
            "tolerance": "T_B_RESIDUAL_V3",
        },
        "PRE_RELEASE_WINDOW": {
            "cases": ["release_02b17a33"],
            "replaces_v2_row": "FORCE_STATS_B_PRE_RELEASE (NOT_EMITTED)",
            "window": "positions = references_v2.select_prerelease_window(force_true_times_s[sample_index], "
                      "controls.release_at_s); inclusive sample identities [first, last] of that contiguous prefix",
            "event_semantics": "release_at_s is the scheduled controller command. Grasp-contact loss and the observable "
                               "mechanical response follow it causally and are not inferred from FORCE or LPT; every "
                               "sample acquired before the command is unaffected by the release (causal controller, "
                               "causal filter). The window is evaluator-selected and retrospective.",
            "computation": "EVALUATOR_CONTROLLED_PRODUCT_WINDOW_COMPUTATION: Plate2Bar "
                           "scripts/corpus/lake_window_request.py at a pinned revision, selection_authority "
                           "EVALUATOR_SELECTED_RETROSPECTIVE, over the lake SOURCE manifest and force.csv whose "
                           "digests equal the consumer bundle's declared inputs. Its evidence identity "
                           "(computation_id, request sha256, revision, native sha) is separate from the consumer "
                           "attempt; it is not a consumer release detection.",
            "rows": {
                "PRE_RELEASE_WINDOW_A": "window statistics against the independent exact-rational recomputation over "
                                        "the same window (T_A_MEAN, T_A_PEAK, T_A_INTEGRAL)",
                "PRE_RELEASE_DESCRIPTOR_IDENTITY_A": "window descriptor_sha256 equals the consumer's published "
                                                     "force_observation descriptor_sha256 (EXACT)",
                "FORCE_STATS_B_PRE_RELEASE": "window statistics against MODEL_REFERENCE_NOISELESS_V1 at the same "
                                             "samples (T_B_FORCE_V3)"},
        },
    },
    "guided_events_algorithm": GUIDED_EVENTS_ALGORITHM,
    "tolerances": {
        "T_A_EVENT_IDENTITY": "sample identities, counts and direction EXACT; thresholds |a - b| <= 4u*max(|a|,|b|)",
        "T_B_FORCE_V3": "v2 force_mean/peak/integral threshold formulas with alpha = 1e-3 over a NEW family "
                        "M = 45 (4 planar cases x 3 channels x 3 metrics + 1 pre-release window x 3 x 3): mean and "
                        "integral z = Phi^-1(1 - alpha/(2M)); peak z = Phi^-1(1 - alpha/(2Mn)); model discrepancy "
                        "allowance 0; if the public saturation list intersects the compared samples the row is "
                        "NOT_EMITTED (SATURATION_PRESENT)",
        "T_B_RESIDUAL_V3": "per plate, family M_R = 24 (4 cases x 2 plates x 3 checks), alpha = 1e-3: "
                           "|mean r| <= z*sigma/sqrt(n) + step/2 with z = Phi^-1(1 - alpha/(2 M_R)); "
                           "sigma*sqrt(c_lo/(n-1)) - step/2 <= sd(r) <= sigma*sqrt(c_hi/(n-1)) + step/2 with c_lo, c_hi "
                           "the alpha/(2 M_R) and 1 - alpha/(2 M_R) chi-square(n-1) quantiles (Wilson-Hilferty); "
                           "max |r| <= Phi^-1(1 - alpha/(2 M_R n))*sigma + step/2",
        "EXACT": "string or integer equality",
    },
    "verdict_rule": "the v2 verdict rule applied to the union of carried or re-run v2 rows and the amended rows, "
                    "with each replaced v2 row removed; limitations are listed and never counted as PASS",
    "publication": "one EvaluationReceipt per amended case (execution id res908v3-<case>-<spec12>-<outcome12>) "
                   "with this file as specification; byte readback; an append-only evaluation supersession v3 lists "
                   "the v2 run 2 receipts (and the slack correction receipt) replaced for the amended cases",
    "claim_ceiling": "C0_C1_SOFTWARE_AND_MANUFACTURED_ONLY",
}


def build():
    body = dict(SPEC)
    body["spec_rules_sha256"] = hashlib.sha256(E.canonical_bytes(SPEC)).hexdigest()
    data = E.canonical_bytes(body)
    OUT.write_bytes(data)
    SHA.write_text(body["spec_rules_sha256"] + "  spec-v3-amendment.json (rules digest)\n", encoding="ascii")
    return body["spec_rules_sha256"], hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    print(build())
