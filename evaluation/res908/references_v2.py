"""RES-908 v2 reference computations (observation domain A and statistical B helpers).

Pure Python: fractions, hashlib, struct, math, statistics. No Plate2Bar or BioSynGen import.
The v1 modules (references.py, evaluate.py) are not modified. This module reuses their pure
exact helpers (cos enclosures, polygon, relative map) and adds the v2 corrections:

1. Clock A: endpoint-derived nominal estimate, B_fit about that nominal over the declared
   LPT window ends, exact polygon and beta containment (binary64 one-sided).
2. Cable: versioned clamped polar nominal CABLE_NOMINAL_CLAMPED_POLAR_V1 and the approved
   interval model L in [max(0, ell - q/2), ell + q], theta +- (b + q_theta/2) capped to [0, pi].
3. FORCE B thresholds derived from the producer noise model (independent, post-filter).
4. Canonical binary64 identity, reimplemented from the Plate2Bar definition (not imported).
"""

from fractions import Fraction as F
import hashlib
import math
import struct
from statistics import NormalDist

from . import references as R

# ------------------------------------------------------------ identity (A)


def canonical_binary64_bytes(values):
    """Little-endian IEEE-754 binary64 bytes of a one-dimensional real sequence (C order).

    Reimplements plate2bar_instrument/measurement/serialization.py::canonical_binary64_bytes,
    which is np.ascontiguousarray(value, dtype='<f8').tobytes(order='C'). Rejects complex and
    non-numeric entries.
    """
    out = []
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError("binary64 identity input must be a real numeric sequence")
        out.append(float(v))
    return struct.pack("<%dd" % len(out), *out)


def canonical_binary64_sha256(values):
    return hashlib.sha256(canonical_binary64_bytes(values)).hexdigest()


def recomputed_stream_identity(sample_index, time_s, columns):
    """Identity fields of one SOURCE stream, recomputed from SOURCE (frozen rule new_consumer_outputs item 5,
    tolerance T_A_IDENTITY_RECORD): sample_index first/last/count, gap fields, and canonical binary64 SHA-256 of
    time_s and of every channel column. Boolean channels (slack flags) are converted to 0.0 or 1.0 first.
    columns: {name: values} for channel columns (excluding sample_index and time_s)."""
    idx = [int(v) for v in sample_index]
    if not idx:
        raise ValueError("empty stream")
    steps = [b - a for a, b in zip(idx, idx[1:])]
    canon = {"time_s": canonical_binary64_sha256([float(v) for v in time_s])}
    for name in sorted(columns):
        canon[name] = canonical_binary64_sha256([float(v) for v in columns[name]])
    return {"sample_index": {"first": idx[0], "last": idx[-1], "count": len(idx)},
            "gaps": {"missing_count": sum(s - 1 for s in steps if s > 1),
                     "monotonic_increasing": all(s > 0 for s in steps)},
            "canonical_binary64_sha256": canon}


def sample_identity_record(sample_index, time_s, columns):
    """Recomputed identity of one SOURCE stream: index first/last/count, gaps, binary64 column hashes.

    sample_index: ints. time_s: floats. columns: {name: floats} with the same length.
    gap_count = number of consecutive index steps that are not +1; strictly increasing is required.
    """
    idx = list(sample_index)
    if not idx:
        raise ValueError("empty stream")
    steps = [b - a for a, b in zip(idx, idx[1:])]
    return {
        "sample_index_first": idx[0],
        "sample_index_last": idx[-1],
        "sample_count": len(idx),
        "gap_count": sum(1 for s in steps if s != 1),
        "strictly_increasing": all(s > 0 for s in steps),
        "time_s_binary64_sha256": canonical_binary64_sha256(time_s),
        "channel_binary64_sha256": {name: canonical_binary64_sha256(vals)
                                    for name, vals in sorted(columns.items())},
    }


# ------------------------------------------------------- clock A (exact)

def clock_nominal_from_endpoints(x_edges, y_edges, fit=R.FIT_EDGES):
    """Endpoint-derived nominal map y = alpha_n + beta_n x through fit edges 0 and 3 (exact).

    beta_n = (y3 - y0)/(x3 - x0), alpha_n = y0 - beta_n x0. x: device-native LPT edges,
    y: device-native FORCE edges.
    """
    i0, i1 = fit[0], fit[-1]
    x0, x1 = F(x_edges[i0]), F(x_edges[i1])
    y0, y1 = F(y_edges[i0]), F(y_edges[i1])
    if x1 == x0:
        raise ValueError("degenerate fit endpoints")
    beta = (y1 - y0) / (x1 - x0)
    alpha = y0 - beta * x0
    return alpha, beta


def clock_b_fit(vertices, nominal, x):
    """B_fit at LPT-native x: max over feasible (alpha, beta) vertices of |(alpha-alpha_n) + (beta-beta_n) x|."""
    an, bn = nominal
    x = F(x)
    return max(abs((a - an) + (b - bn) * x) for a, b in vertices)


def clock_b_fit_window(vertices, nominal, window_lo, window_hi):
    """B_fit over a declared window. Convex in x, so the two window ends suffice."""
    return max(clock_b_fit(vertices, nominal, F(window_lo)), clock_b_fit(vertices, nominal, F(window_hi)))


def binary64_upper_ok(consumer, exact):
    """Consumer upper bound: consumer >= exact and consumer - exact <= 16u|exact| (+ underflow floor)."""
    c, e = F(consumer), F(exact)
    return c >= e and c - e <= 16 * R.U * abs(e) + F(1, 2 ** 1022)


def binary64_lower_ok(consumer, exact):
    """Consumer lower bound: consumer <= exact and exact - consumer <= 16u|exact| (+ underflow floor)."""
    c, e = F(consumer), F(exact)
    return c <= e and e - c <= 16 * R.U * abs(e) + F(1, 2 ** 1022)


def binary64_interval_contains(lo_c, hi_c, exact_lo, exact_hi):
    """Sound one-sided containment: lo_c <= exact_lo and hi_c >= exact_hi. Width is not constrained,
    so a wider binary64 interval passes and is reported as width. Never equality."""
    return F(lo_c) <= F(exact_lo) and F(hi_c) >= F(exact_hi)


# ------------------------------------------------- cable (A, approved model)

def cable_angle_domain(theta_obs, error_w):
    """Clamping is legal only if theta_obs is outside [0, pi] AND inside [-w, pi + w].

    Returns (outside_0_pi, inside_uncertainty_domain). error_w = b + q_theta/2.
    """
    t, w = F(theta_obs), F(error_w)
    outside = t < 0 or t > R.PI_HI
    inside = (-w <= t) and (t <= R.PI_HI + w)
    return outside, inside


def clamp_theta(theta):
    """clamp(theta, 0, pi) on the rational grid. Values above PI_HI map to PI_HI, whose cosine
    differs from cos(pi) by under 1e-28, far below the cable tolerance. Values in [0, PI_HI] are
    kept exactly, so no cosine shift is introduced inside the interval."""
    t = F(theta)
    if t <= 0:
        return F(0)
    if t > R.PI_HI:
        return R.PI_HI
    return t


def cable_nominal_clamped_polar_v1(readings, thetas):
    """CABLE_NOMINAL_CLAMPED_POLAR_V1: dz_i = L_i cos(clamp(theta_i)) - L_0 cos(clamp(theta_0)).

    Each cosine is the midpoint of a rigorous enclosure (width below 2^-79), so the midpoint error is
    far below T_A_CABLE_NOMINAL. Sample 0 is exactly 0 by identity (same reading and angle).
    """
    lo0, hi0 = R.cos_enclosure(clamp_theta(thetas[0]))
    h0 = F(readings[0]) * (lo0 + hi0) / 2
    out = [F(0)]
    for length, theta in zip(readings[1:], thetas[1:]):
        lo, hi = R.cos_enclosure(clamp_theta(theta))
        out.append(F(length) * (lo + hi) / 2 - h0)
    return out


def cable_height_interval_v2(reading, quantum, theta_hat, theta_w):
    """Outer height interval of H = L cos(theta) for L in [max(0, ell - q/2), ell + q] and
    theta in [max(0, theta_hat - w), min(pi, theta_hat + w)] with w = b + q_theta/2.

    The lower length excess q/2 is the bounded residual slack excess of a non-slack sample: the
    slack flag is spool > length + q/2, so spool - length <= q/2 and the floor encoder gives L >= ell - q/2.
    """
    ell, q, th, w = F(reading), F(quantum), F(theta_hat), F(theta_w)
    l_lo = max(F(0), ell - q / 2)
    l_hi = ell + q
    t_lo = max(F(0), th - w)
    t_hi = min(R.PI_HI, th + w)
    return R.length_cos_interval(l_lo, l_hi, t_lo, t_hi)


def cable_displacement_interval_v2(readings, thetas, quantum, theta_w):
    """Per-sample dz intervals relative to the acquired zero. Sample 0 is exactly [0, 0] by identity."""
    heights = [cable_height_interval_v2(readings[i], quantum, thetas[i], theta_w) for i in range(len(readings))]
    lo0, hi0 = heights[0]
    out = [(F(0), F(0))]
    for lo, hi in heights[1:]:
        out.append((lo - hi0, hi - lo0))
    return out


def cable_interval_tolerance_v2(reading_i, reading_0, lo, hi):
    """T_A_CABLE_INTERVAL_V2: 4e-15 (L_i + L_0) + 4 u max(|lo|, |hi|). Same form as v1, v2 endpoints."""
    return F("4e-15") * (F(reading_i) + F(reading_0)) + 4 * R.U * max(abs(F(lo)), abs(F(hi)))


def cable_width_ratio(consumer_lo, consumer_hi, exact_lo, exact_hi):
    """Consumer width over exact width (informational). None when the exact width is zero."""
    ew = F(exact_hi) - F(exact_lo)
    if ew == 0:
        return None
    return float((F(consumer_hi) - F(consumer_lo)) / ew)


# --------------------------------------------------- FORCE statistical B (derived)

# Model-discrepancy allowance: zero. The protected reference is the noiseless filtered model sampled at
# the SAME true acquisition instants as the observed samples (spatial only: MODEL_REFERENCE_NOISELESS_V1 at
# protected force_true_times_s; planar FORCE is not compared). Mean, peak and integral therefore
# compare like with like, and nothing in the statistic depends on a timing or interpolation mismatch.
FORCE_MODEL_DISCREPANCY_ALLOWANCE_N = F(0)
# Family-wise statistical control (fixed in the rules before any protected access).
# alpha = 1e-3 is the family-wise two-sided false-FAIL budget over all B statistical FORCE comparisons in the
# cohort. M_FAMILY = 36 = 4 spatial cases x 3 channels (left, right, total) x 3 metrics (mean, peak, integral),
# counted whether or not the consumer emits the quantity. Mean and integral use a Bonferroni z over the family.
# Peaks use the stricter union bound over the n samples as well, so the peak z is Phi^-1(1 - alpha/(2 m n)).
# The union bound holds under dependence, so the shared spatial noise seeds do not invalidate it.
STAT_ALPHA = 1e-3
M_FAMILY = 36
Z_FAMILY = NormalDist().inv_cdf(1 - STAT_ALPHA / (2 * M_FAMILY))


def force_channel_sigma(*, spatial_noise_sd_n=None, planar_noise_sd=None, planar_scale=None):
    """Per-channel post-filter noise SD in newtons.

    Spatial: SOURCE manifest force.noise_sd_n (0.15), the same for both plates.
    Planar: SOURCE operator_notes force_front_end noise_sd for the FZ channel (public). The per-case noise
    scale is already applied in that front end (paired_export.py:291), so no protected value is needed.
    The planar FORCE comparison is not performed (MODEL_DOMAIN_MISMATCH_NOT_COMPARED); this helper only
    gives the public number.
    """
    if spatial_noise_sd_n is not None:
        return float(spatial_noise_sd_n)
    if planar_noise_sd is None:
        raise ValueError("planar sigma needs the SOURCE front-end noise_sd (FZ channel)")
    return float(planar_noise_sd)


def force_mean_threshold(sigma, n, step, total=False):
    """STATISTICAL mean threshold Z_FAMILY * sigma_mean + step/2 + allowance.

    The acquisition draws noise independently per sample and per channel (post-filter), so the mean of
    n samples has SD sigma/sqrt(n). Left and right draws are independent, so the total has sqrt(2) sigma/sqrt(n).
    Round-to-nearest quantization contributes at most step/2 to each sample, deterministically.
    """
    if n < 1:
        raise ValueError("n must be positive")
    scale = math.sqrt(2) if total else 1.0
    return Z_FAMILY * scale * sigma / math.sqrt(n) + step / 2 + float(FORCE_MODEL_DISCREPANCY_ALLOWANCE_N)


def force_peak_threshold(sigma, n, step, total=False):
    """STATISTICAL peak threshold z sigma_total + step/2 + allowance, with z = Phi^-1(1 - alpha/(2 m n)).

    |max_k |y_k| - max_k |r_k|| <= max_k |noise_k + quant_k| over the same n sample instants, and a
    union bound over n two-sided Gaussian tails gives failure probability at most STAT_ALPHA.
    """
    if n < 1:
        raise ValueError("n must be positive")
    z = NormalDist().inv_cdf(1 - STAT_ALPHA / (2 * M_FAMILY * n))
    scale = math.sqrt(2) if total else 1.0
    return z * scale * sigma + step / 2 + float(FORCE_MODEL_DISCREPANCY_ALLOWANCE_N)


def trapezoid_weights(native_times):
    """Native-timebase trapezoid weights (exact Fractions) used by the observation-domain integral."""
    t = [F(v) for v in native_times]
    if len(t) < 2:
        raise ValueError("at least two samples required")
    dt = [b - a for a, b in zip(t, t[1:])]
    return [dt[0] / 2] + [(dt[k - 1] + dt[k]) / 2 for k in range(1, len(dt))] + [dt[-1] / 2]


def force_integral_threshold(sigma, weights, step, total=False):
    """STATISTICAL integral threshold Z_FAMILY sigma sqrt(sum w^2) (x sqrt2 for total) + step/2 sum w + allowance.

    The integral is a linear combination of independent noise terms, so its SD is sigma sqrt(sum w^2).
    Labelled NOMINAL_GRID_NOT_PHYSICAL_TIME: the weights come from native (nominal) time labels.
    """
    w = [float(v) for v in weights]
    scale = math.sqrt(2) if total else 1.0
    return (Z_FAMILY * scale * sigma * math.sqrt(sum(v * v for v in w)) + step / 2 * sum(w)
            + float(FORCE_MODEL_DISCREPANCY_ALLOWANCE_N))


def select_prerelease_window(true_force_times_s, release_time_s):
    """Protected B-phase window: sample k is pre-release iff its TRUE physical time is below the release time.

    Returns the sample positions, which must be a contiguous prefix. Never computed in phase A.
    """
    release = F(release_time_s)
    window = [k for k, t in enumerate(true_force_times_s) if F(t) < release]
    if window != list(range(len(window))):
        raise ValueError("pre-release window must be a contiguous prefix")
    return window


# ----------------------------------------------------------- refusal tables

COMMON_SCOPES = ("COUPLED_MECHANICS", "POWER", "BAR_COM", "SYSTEM_COM", "TRAJECTORY_3D",
                 "IMPACT_PEAK", "PEAK_RFD", "TRANSIENT_BANDWIDTH")


def refusal_expectation(*, spatial=False, jitter=False, slack=False):
    """Explicit (code, scope) expectation for one case. Every emitted refusal must match exactly.

    Common to every package (item 8): SCOPE_NOT_ADMITTED for the eight scopes and
    MECHANICAL_OBSERVABILITY_INSUFFICIENT for SYSTEM_MECHANICS. Case-specific additions are the
    jitter time_fused refusal, the slack projection refusal, and the spatial PROCESSING_STATE_UNSUPPORTED
    refusal on product_automatic_analysis (correct for the manufactured filtered FORCE label only).
    """
    expected = {("SCOPE_NOT_ADMITTED", scope) for scope in COMMON_SCOPES}
    expected.add(("MECHANICAL_OBSERVABILITY_INSUFFICIENT", "SYSTEM_MECHANICS"))
    if jitter:
        expected.add(("UNBOUNDED_SAMPLE_JITTER_DECLARED", "time_fused"))
    if slack:
        expected.add(("CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED", "planar_cable_projection"))
    if spatial:
        expected.add(("PROCESSING_STATE_UNSUPPORTED", "product_automatic_analysis"))
    return expected


# Scientific correspondence: producer code (biosyngen/i2/cable_geometry.py, spatial/cable_observation.py)
# to product code (refusal.json / cable_projection.json). Both mean "no vertical reconstruction on slack".
SLACK_CODE_CORRESPONDENCE = {
    "producer_code": "SLACK_CABLE_VERTICAL_RECONSTRUCTION_REFUSED",
    "product_code": "CABLE_SLACK_VERTICAL_RECONSTRUCTION_REFUSED",
    "meaning": "a sample has spool excess above q/2, so no vertical interval or height is emitted",
}


def compare_refusals(emitted, expected):
    """Exact set comparison of (code, scope) pairs. PASS only if nothing is missing and nothing is unexpected."""
    emitted = {tuple(x) for x in emitted}
    missing = sorted(expected - emitted)
    unexpected = sorted(emitted - expected)
    return {"status": "PASS" if not missing and not unexpected else "FAIL",
            "missing": [list(x) for x in missing], "unexpected": [list(x) for x in unexpected]}
