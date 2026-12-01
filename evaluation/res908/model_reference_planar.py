"""PLANAR_MODEL_REFERENCE_NOISELESS_V1: evaluator-only noiseless reference for the planar vertical FORCE channels.

RES-908 amendment v3 (lane C). Applied only in the protected phase. It rebuilds the declared planar dual-plate
instrument chain for the vertical channel FZ of each plate, without noise and without the ADC:

  1. Contact-to-plate routing (pinned producer biosyngen/i2/instruments.py:124-160 _plate_wrenches):
     the guided apparatus has contacts 'left'/'right' bound to plate sides LEFT/RIGHT
     (biosyngen/i2/paired_export.py:91-94); the multibody fixtures route every contact whose
     truth-reference contact_specs[].plate_frame is not None to plate_frame.side; others (bar_floor) are not routed.
  2. Piecewise-constant latent (Fx, Fz) per plate per physics frame from truth-support-intervals
     (paired_export.py:326-327 writes start_s, end_s, contact_id, fx_N, fz_N for every frame contact).
  3. Analog grid at analog_rate_hz (10 kHz): sample k holds the frame whose start is the last start <= k*dt
     (instruments.py:170-176), plus Dirac impulses as area/dt in bin min(n-1, int(t/dt)) (instruments.py:177-182).
  4. Vertical transducer row FZ = g[1][0]*Fx + g[1][1]*Fz + g[1][2]*My + offset[1] (instruments.py:183-186).
     The reference REQUIRES g[1][2] == 0 (declared in public SOURCE force_front_end); then My is not needed.
     If g[1][2] != 0 it refuses with REFERENCE_INSUFFICIENT_PLATE_MOMENT (contact points are not reconstructed).
  5. Causal 2nd-order Butterworth (bilinear, pre-warped) at filter_cutoff_hz, state initialised at the first
     transduced value (instruments.py:187-195). Coefficients are computed here independently.
  6. Linear interpolation of the filtered analog channel at the protected TRUE force acquisition instants
     (instruments.py:200-209), k = min(int(t/dt), n-2). Noise (Gaussian, noise_sd[1]) and the ADC
     (round to adc_range[1]/2**(adc_bits-1)) are NOT applied; they are the registered statistical model that the
     comparison tolerances account for.

Independence and its ceiling: the code below is written independently of the producer (no producer import);
the MODEL DEFINITION (stage order, initial condition, interpolation) is shared with the producer by construction,
because the reference is the declared instrument model. Agreement therefore verifies conformance to the declared
manufactured instrument model (class B), not physical validity, calibration or empirical accuracy (C0/C1 only).
The latent force itself is never substituted for the filtered instrument observation.
"""

from bisect import bisect_right
import csv
import io
import json
import math

NAME = "PLANAR_MODEL_REFERENCE_NOISELESS_V1"
VERSION = "1.0"
GUIDED_ROUTING = {"left": "left", "right": "right"}  # paired_export.py:91-94 (contact_id s, plate side s.upper())


class ReferenceInsufficient(RuntimeError):
    """A quantity indispensable to the vertical channel cannot be recovered from the retained reference."""


def butterworth2(cutoff_hz, rate_hz):
    """Bilinear-transform 2nd-order Butterworth low-pass with frequency pre-warping (independent derivation).

    H(s) = 1 / (s^2/wc^2 + sqrt(2) s/wc + 1), s = (2/T)(z-1)/(z+1), wc pre-warped so K = tan(pi fc / fs).
    """
    k = math.tan(math.pi * cutoff_hz / rate_hz)
    q = 1.0 / math.sqrt(2.0)
    norm = 1.0 / (1.0 + k / q + k * k)
    b = (k * k * norm, 2.0 * k * k * norm, k * k * norm)
    a = (1.0, 2.0 * (k * k - 1.0) * norm, (1.0 - k / q + k * k) * norm)
    return b, a


def front_end(manifest):
    """Public SOURCE front-end parameters for the FZ rows (operator_notes.force_front_end, paired_export.py:291)."""
    notes = json.loads(manifest["operator_notes"])
    fe = notes["force_front_end"]
    out = {"cutoff_hz": float(fe["filter_cutoff_hz"]), "analog_rate_hz": float(fe["analog_rate_hz"]),
           "adc_step_n": float(fe["adc_range"][1]) / 2 ** (int(fe["adc_bits"]) - 1),
           "adc_range_n": float(fe["adc_range"][1]), "plates": {}}
    for side in ("left", "right"):
        row = [float(v) for v in fe[side]["gain"][1]]
        out["plates"][side] = {"g_fx": row[0], "g_fz": row[1], "g_my": row[2],
                               "offset_n": float(fe[side]["offset"][1]), "noise_sd_n": float(fe[side]["noise_sd"][1])}
    return out


def routing(kind, reference):
    """contact_id -> plate side ('left'/'right') for routed contacts, in producer summation order."""
    if kind in ("PLANAR_CONSTRAINED_GUIDE", "PLANAR_CONSTRAINED_GUIDE_JITTER"):
        return dict(GUIDED_ROUTING)
    specs = reference.get("contact_specs")
    if specs is None:
        raise ReferenceInsufficient("contact_specs absent: contact-to-plate routing cannot be recovered")
    out = {}
    for spec in specs:
        frame = spec.get("plate_frame")
        if frame is not None:
            out[spec["contact_id"]] = str(frame["side"]).lower()
    if set(out.values()) - {"left", "right"}:
        raise ReferenceInsufficient("unknown plate side in contact_specs")
    return out


def frames_from_support(support_csv_bytes, physics_times_s, route):
    """Per-frame per-plate (Fx, Fz) on the physics frame grid.

    Frames are the consecutive physics_times_s pairs. Every support row must name one of those pairs; a frame
    without routed rows carries zero load (the producer's dict default). Returns (starts, t_end, loads) with
    loads[i] = {'left': (fx, fz), 'right': (fx, fz)}.
    """
    times = [float(t) for t in physics_times_s]
    index = {(times[i], times[i + 1]): i for i in range(len(times) - 1)}
    sums = [{"left": [0.0, 0.0], "right": [0.0, 0.0]} for _ in range(len(times) - 1)]
    order = {cid: n for n, cid in enumerate(route)}
    rows = list(csv.reader(io.StringIO(support_csv_bytes.decode("utf-8"))))
    if rows[0] != ["start_s", "end_s", "contact_id", "fx_N", "fz_N"]:
        raise ReferenceInsufficient("support_intervals.csv header differs from paired_export.py:326")
    per_frame = {}
    for r in rows[1:]:
        key = (float(r[0]), float(r[1]))
        if key not in index:
            raise ReferenceInsufficient(f"support interval {key} is not a physics frame")
        if r[2] in route:
            per_frame.setdefault(index[key], []).append((order[r[2]], route[r[2]], float(r[3]), float(r[4])))
    for i, items in per_frame.items():
        for _, side, fx, fz in sorted(items):  # producer sums in contact_specs order starting from 0.0
            sums[i][side][0] += fx
            sums[i][side][1] += fz
    loads = [{s: tuple(v[s]) for s in ("left", "right")} for v in sums]
    return times[:-1], times[-1], loads


def routed_impulses(reference, route):
    """[(time_s, side, jx, jz)] for impacts on routed contacts (instruments.py:150-158)."""
    out = []
    for imp in reference.get("impulses_N_s", []) or []:
        if imp["contact_id"] in route:
            jx, jz = imp["impulse_world_n_s"]
            out.append((float(imp["time_s"]), route[imp["contact_id"]], float(jx), float(jz)))
    return out


def noiseless_fz(fe, starts, t_end, loads, impulses, instants_s):
    """Noiseless filtered FZ per plate at the given true instants. Returns {'left': [...], 'right': [...]}."""
    dt = 1.0 / fe["analog_rate_hz"]
    n = int(math.floor(t_end / dt)) + 1
    b, a = butterworth2(fe["cutoff_hz"], fe["analog_rate_hz"])
    out = {}
    for side in ("left", "right"):
        p = fe["plates"][side]
        if p["g_my"] != 0.0:
            raise ReferenceInsufficient(
                f"REFERENCE_INSUFFICIENT_PLATE_MOMENT: {side} FZ row moment gain {p['g_my']} != 0 needs My, "
                "which needs contact points not reconstructed by this reference")
        fx = [0.0] * n
        fz = [0.0] * n
        for k in range(n):
            t = k * dt
            i = max(0, min(len(starts) - 1, bisect_right(starts, t) - 1))
            fx[k], fz[k] = loads[i][side]
        for time_s, s, jx, jz in impulses:
            if s != side:
                continue
            k = min(n - 1, int(time_s / dt))
            fx[k] += jx / dt
            fz[k] += jz / dt
        x = [p["g_fx"] * fx[k] + p["g_fz"] * fz[k] + p["offset_n"] for k in range(n)]
        y1 = y2 = x1 = x2 = x[0]
        y = [0.0] * n
        for k in range(n):
            v = b[0] * x[k] + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
            x2, x1, y2, y1 = x1, x[k], y1, v
            y[k] = v
        vals = []
        for t in instants_s:
            pos = float(t) / dt
            k = min(int(pos), n - 2)
            w = pos - k
            vals.append(y[k] + w * (y[k + 1] - y[k]))
        out[side] = vals
    return out


def planar_reference(kind, reference, support_csv_bytes, manifest, sample_index):
    """Full reference for the SOURCE FORCE rows identified by sample_index (protected true instants)."""
    fe = front_end(manifest)
    route = routing(kind, reference)
    starts, t_end, loads = frames_from_support(support_csv_bytes, reference["physics_times_s"], route)
    impulses = routed_impulses(reference, route)
    true_times = reference["force_true_sample_times_s"]
    instants = [float(true_times[s]) for s in sample_index]
    model = noiseless_fz(fe, starts, t_end, loads, impulses, instants)
    return {"name": NAME, "version": VERSION, "front_end": fe, "model": model, "instants_s": instants,
            "routed_contacts": sorted(route), "impulse_count": len(impulses), "frame_count": len(loads)}
