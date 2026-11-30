"""Independent observation-domain (A-type) reference computations for RES-908.

Pure Python with fractions and the standard library only. No Plate2Bar import,
no numpy. Inputs are authorized SOURCE observations and declared instrument
constants. Nothing here reads TRUTH, reference edge values, derived/vertical.csv
or consumer output. Exact quantities use Fraction; each binary64 input converts
to Fraction exactly.

The statistical helpers at the bottom are B-phase acceptance thresholds. They
are statistical 4-sigma thresholds, not deterministic bounds.
"""

from fractions import Fraction as F
import math
from statistics import NormalDist

U = F(1, 2 ** 53)  # binary64 unit roundoff
COS_REMAINDER_LIMIT = F(1, 2 ** 80)
PI_LO = F(314159265358979, 10 ** 14)  # 3.14159265358979 <= pi
PI_HI = F(314159265358980, 10 ** 14)  # pi <= 3.14159265358980
PI_EPS = F(1, 10 ** 14)

CLOCK_P = F(1, 1000)
BETA_MIN = (1 - CLOCK_P) / (1 + CLOCK_P)
BETA_MAX = (1 + CLOCK_P) / (1 - CLOCK_P)
ALPHA_BOUND = 3600 * (1 + BETA_MAX)

FIT_EDGES = (0, 3)
HELD_OUT_EDGES = (1, 2)

FORCE_NOISE_SD_N = 0.15
FORCE_ADC_STEP_N = 5000 / 32768  # 0.152587890625 exact in binary64
FORCE_FILTER_F = 0.2  # 2*fc/fs with fc = 100 Hz, fs = 1000 Hz


# ---------------------------------------------------------------- clock (A)

def _halfspaces(pairs, bound):
    """Constraints a*alpha + b*beta <= c for y = alpha + beta*x, each edge consistent within bound."""
    e = F(bound)
    cons = []
    for x, y in pairs:
        cons.append((F(1), x - e, y + e))       # alpha + beta(x-e) <= y+e
        cons.append((F(-1), -(x + e), -(y - e)))  # alpha + beta(x+e) >= y-e
    return cons


def _bounds():
    return [(F(0), F(1), BETA_MAX), (F(0), F(-1), -BETA_MIN),
            (F(1), F(0), ALPHA_BOUND), (F(-1), F(0), ALPHA_BOUND)]


def _vertices(cons):
    """Feasible vertices of a bounded polygon by exact pairwise line intersections."""
    found = []
    for i in range(len(cons)):
        a1, b1, c1 = cons[i]
        for j in range(i + 1, len(cons)):
            a2, b2, c2 = cons[j]
            det = a1 * b2 - a2 * b1
            if det == 0:
                continue
            alpha = (c1 * b2 - c2 * b1) / det
            beta = (a1 * c2 - a2 * c1) / det
            if all(a * alpha + b * beta <= c for a, b, c in cons) and (alpha, beta) not in found:
                found.append((alpha, beta))
    return found


def affine_identification(device_edges, reference_edges, bound, fit=FIT_EDGES, held_out=HELD_OUT_EDGES):
    """Bounded affine identification between two device clocks from four capture edges.

    Both devices observe the same four external pulse edges, so the relative map
    y = alpha + beta*x from LPT-native edges (x = device_edges) to FORCE-native edges
    (y = reference_edges) is identifiable from device-native edges alone. This is a RELATIVE
    device map only; it does not establish physical SI time. Each edge carries capture error
    bound e on each side. The argument name reference_edges is historical: it is the second
    device's native edges. Protected reference edge times are never passed here.

    Returns a dict with status ADMITTED, REFUSED_FIT_INFEASIBLE, or REFUSED_HELD_OUT_INFEASIBLE. For
    ADMITTED it includes exact feasible vertices, their centroid, the base halfspaces and the
    held-out feasibility flag.
    """
    x = [F(v) for v in device_edges]
    y = [F(v) for v in reference_edges]
    if len(x) != 4 or len(y) != 4 or F(bound) < 0:
        raise ValueError("four device and four reference edges with nonnegative bound required")
    fit_pairs = [(x[i], y[i]) for i in fit]
    held_pairs = [(x[i], y[i]) for i in held_out]
    base = _halfspaces(fit_pairs, bound) + _bounds()
    vertices = _vertices(base)
    if not vertices:
        return {"status": "REFUSED_FIT_INFEASIBLE", "vertices": [], "held_out_feasible": False}
    joint = _halfspaces(fit_pairs + held_pairs, bound) + _bounds()
    held_ok = bool(_vertices(joint))
    if not held_ok:
        return {"status": "REFUSED_HELD_OUT_INFEASIBLE", "vertices": vertices, "held_out_feasible": False}
    count = len(vertices)
    centre = (sum(a for a, _ in vertices) / count, sum(b for _, b in vertices) / count)
    return {"status": "ADMITTED", "vertices": vertices, "centre": centre, "held_out_feasible": True,
            "halfspaces": base}


def clock_envelope(ident, x, centre=None):
    """max over feasible vertices of |Delta alpha + Delta beta * x| about centre (default: own centroid)."""
    if ident["status"] != "ADMITTED":
        raise ValueError("no envelope for a refused identification")
    ac, bc = ident["centre"] if centre is None else (F(centre[0]), F(centre[1]))
    x = F(x)
    return max(abs((a - ac) + (b - bc) * x) for a, b in ident["vertices"])


def affine_membership(ident, alpha, beta, slack):
    """True if (alpha, beta) satisfies every base halfspace of the feasible polygon within slack (seconds)."""
    if ident["status"] != "ADMITTED":
        return False
    slack = F(slack)
    alpha, beta = F(alpha), F(beta)
    return all(a * alpha + b * beta <= c + slack for a, b, c in ident["halfspaces"])


# ------------------------------------------------------------- force (A)

def force_statistics(times, left, right, window):
    """Exact mean, peak and native-timebase trapezoid integral for left, right and total.

    window: increasing sample positions into the stream arrays (contiguous for RES-908).
    times: native time_s values (floats). left/right: force values (floats, N).
    Returns {channel: {n, mean, peak, integral, tol_mean, tol_peak, tol_integral}} with
    exact Fraction values and Fraction tolerances from the T_A_* formulas in the spec.
    """
    window = list(window)
    if len(window) < 2 or any(b <= a for a, b in zip(window, window[1:])):
        raise ValueError("window must be at least two increasing sample positions")
    t = [F(times[i]) for i in window]
    series = {
        "left": [F(left[i]) for i in window],
        "right": [F(right[i]) for i in window],
    }
    series["total"] = [a + b for a, b in zip(series["left"], series["right"])]
    t_max = max(abs(v) for v in t)
    out = {}
    for name, xs in series.items():
        n = len(xs)
        mean = sum(xs) / n
        peak = max(abs(v) for v in xs)
        x_max = peak
        terms = [(t[k + 1] - t[k]) * (xs[k] + xs[k + 1]) / 2 for k in range(n - 1)]
        integral = sum(terms)
        out[name] = {
            "n": n,
            "mean": mean,
            "peak": peak,
            "integral": integral,
            "tol_mean": 2 * n * U * x_max,
            "tol_peak": 2 * U * x_max,
            "tol_integral": (n + 2) * U * sum(abs(v) for v in terms) + 2 * n * U * t_max * x_max,
        }
    return out


def within(consumer_value, reference, tolerance):
    """Exact comparison of a binary64 consumer value with an exact reference. Returns (ok, diff)."""
    diff = abs(F(consumer_value) - F(reference))
    return diff <= F(tolerance), diff


# ----------------------------------------------------------- cable (A)

def cos_enclosure(theta):
    """Rigorous enclosure (lo, hi) of cos(theta) for rational theta via Taylor with remainder bound.

    Remainder after degree 2k is bounded by |theta|^(2k+2)/(2k+2)!, the magnitude of the next
    term, so the enclosure is [partial - |next|, partial + |next|].
    """
    x2 = F(theta) * F(theta)
    total = F(0)
    term = F(1)
    k = 0
    while True:
        total += term
        nxt = -term * x2 / ((2 * k + 1) * (2 * k + 2))
        if abs(nxt) <= COS_REMAINDER_LIMIT:
            return total - abs(nxt), total + abs(nxt)
        term = nxt
        k += 1


def cos_range(a, b):
    """Outer enclosure (lo, hi) of {cos theta : a <= theta <= b} over rational endpoints."""
    a, b = F(a), F(b)
    if a > b:
        raise ValueError("interval endpoints out of order")
    lows, highs = [], []
    for theta in (a, b):
        lo, hi = cos_enclosure(theta)
        lows.append(lo)
        highs.append(hi)
    k_lo = math.floor(a / PI_HI) - 1
    k_hi = math.ceil(b / PI_LO) + 1
    for k in range(k_lo, k_hi + 1):
        if k * PI_HI >= a - PI_EPS and k * PI_LO <= b + PI_EPS:
            value = F(1) if k % 2 == 0 else F(-1)
            lows.append(value)
            highs.append(value)
    return min(lows), max(highs)


def length_cos_interval(length_lo, length_hi, theta_lo, theta_hi):
    """Outer enclosure of {L cos theta : L in [length_lo, length_hi], theta in [theta_lo, theta_hi]}."""
    l1, l2 = F(length_lo), F(length_hi)
    if l1 < 0 or l2 < l1:
        raise ValueError("length interval must be nonnegative and ordered")
    c_lo, c_hi = cos_range(theta_lo, theta_hi)
    products = [l1 * c_lo, l1 * c_hi, l2 * c_lo, l2 * c_hi]
    return min(products), max(products)


def cable_height_interval(reading, quantum, theta_hat, theta_error):
    """Exact-model height interval for one floor-encoder reading and one inclinometer reading.

    The true length lies in [reading, reading + quantum] (floor encoder). The true polar angle
    lies in [theta_hat - theta_error, theta_hat + theta_error], with theta_error = bound + resolution/2.
    """
    return length_cos_interval(F(reading), F(reading) + F(quantum),
                               F(theta_hat) - F(theta_error), F(theta_hat) + F(theta_error))


def cable_displacement_interval(reading_i, theta_i, reading_0, theta_0, quantum, theta_error):
    """Interval of L_i cos(theta_i) - L_0 cos(theta_0) under the declared instrument model."""
    lo_i, hi_i = cable_height_interval(reading_i, quantum, theta_i, theta_error)
    lo_0, hi_0 = cable_height_interval(reading_0, quantum, theta_0, theta_error)
    return lo_i - hi_0, hi_i - lo_0


def cable_nominal_displacement(reading_i, theta_i, reading_0, theta_0):
    """Nominal projection L_i cos(theta_i) - L_0 cos(theta_0) from observed readings (exact to 2^-80 scale)."""
    lo_i, hi_i = cos_enclosure(theta_i)
    lo_0, hi_0 = cos_enclosure(theta_0)
    return F(reading_i) * (lo_i + hi_i) / 2 - F(reading_0) * (lo_0 + hi_0) / 2


def cable_nominal_tolerance(reading_i, reading_0, displacement):
    """T_A_CABLE_NOMINAL: 4e-15*(L_i + L_0) + 4*u*|dz|."""
    return F("4e-15") * (F(reading_i) + F(reading_0)) + 4 * U * abs(F(displacement))


def cable_interval_tolerance(reading_i, reading_0, lo, hi):
    """T_A_CABLE_INTERVAL: 4e-15*(L_i + L_0) + 4*u*max(|lo|,|hi|)."""
    return F("4e-15") * (F(reading_i) + F(reading_0)) + 4 * U * max(abs(F(lo)), abs(F(hi)))


def guide_attachment_tolerance(displacement_i, displacement_0):
    """T_A_GUIDE_ATTACHMENT: 4*u*(|d_i| + |d_0|)."""
    return 4 * U * (abs(F(displacement_i)) + abs(F(displacement_0)))


# ------------------------------------------------ B-phase statistics (helpers)

def sigma_effective():
    """Effective noise SD after the conservative effective-count factor f = 2*fc/fs."""
    return FORCE_NOISE_SD_N / math.sqrt(FORCE_FILTER_F)


def b_force_mean_tolerance(n):
    """STATISTICAL 4-sigma threshold for the mean over n samples plus the deterministic quantization term."""
    if n < 1:
        raise ValueError("n must be positive")
    return 4 * sigma_effective() / math.sqrt(n) + FORCE_ADC_STEP_N / 2


def b_force_peak_tolerance(n):
    """STATISTICAL threshold: sigma_eff * z_n + step/2 with per-window failure probability 1e-3."""
    if n < 1:
        raise ValueError("n must be positive")
    z = NormalDist().inv_cdf(1 - 0.0005 / n)
    return sigma_effective() * z + FORCE_ADC_STEP_N / 2


def b_force_integral_tolerance(native_times):
    """STATISTICAL 4-sigma on the trapezoid noise plus the deterministic quantization bound."""
    t = [float(v) for v in native_times]
    if len(t) < 2:
        raise ValueError("at least two samples required")
    dt = [b - a for a, b in zip(t, t[1:])]
    weights = [dt[0] / 2] + [(dt[k - 1] + dt[k]) / 2 for k in range(1, len(dt))] + [dt[-1] / 2]
    noise = 4 * sigma_effective() * math.sqrt(sum(w * w for w in weights))
    return noise + FORCE_ADC_STEP_N / 2 * sum(weights)


# ------------------------------------------------- relative device map (A and B)

def parse_rational(text):
    """Parse a consumer rational written as 'num/den' (den > 0, integers). Exact."""
    if not isinstance(text, str) or text.count("/") != 1:
        raise ValueError("rational must be a 'num/den' string")
    num_text, den_text = text.split("/")
    num, den = int(num_text), int(den_text)
    if den <= 0:
        raise ValueError("denominator must be positive")
    return F(num, den)


def device_rate(drift_ppm):
    """Exact rate = 1 + drift_ppm * 1e-6 (producer DeviceClock.rate_scale, biosyngen/i1/instruments.py)."""
    return 1 + F(drift_ppm) * F(1, 10 ** 6)


def true_relative_map(lpt_native_s, clock_lpt, clock_force):
    """y_true(x) = oF + rF*(x - oL)/rL, the protected relative map from LPT-native to FORCE-native time.

    clock_lpt and clock_force are mappings with offset_s and drift_ppm (protected clocks.lpt and
    clocks.force, or force_clock and lpt_clock for the spatial reference). Exact Fractions.
    """
    o_l, r_l = F(clock_lpt["offset_s"]), device_rate(clock_lpt["drift_ppm"])
    o_f, r_f = F(clock_force["offset_s"]), device_rate(clock_force["drift_ppm"])
    x = F(lpt_native_s)
    return o_f + r_f * (x - o_l) / r_l


def relative_map_check(alpha_c, beta_c, b_total, lpt_window_native_s, clock_lpt, clock_force):
    """Binary B-phase containment of the consumer relative map against the protected true relative map.

    Points: both window ends and every LPT native time inside the window. The consumer map is
    alpha_c + beta_c * x with x LPT-native. alpha_c and beta_c must be exact Fractions
    (parsed from num/den strings). b_total is the consumer's B_total in seconds (exact Fraction).
    No inflation. Returns verdict, margin = B_total - max error, and the location of the max error.
    """
    times = sorted({F(v) for v in lpt_window_native_s})
    if len(times) < 2:
        raise ValueError("window needs at least two LPT samples")
    alpha, beta, bound = F(alpha_c), F(beta_c), F(b_total)
    worst_err, worst_x = F(-1), None
    for x in times:
        err = abs((alpha + beta * x) - true_relative_map(x, clock_lpt, clock_force))
        if err > worst_err:
            worst_err, worst_x = err, x
    return {"pass": worst_err <= bound, "max_error_s": worst_err, "B_total_s": bound,
            "margin_s": bound - worst_err, "max_error_location_lpt_native_s": worst_x,
            "points": len(times), "physical_time_claim": "INFORMATIONAL_NOT_CLAIMED"}
