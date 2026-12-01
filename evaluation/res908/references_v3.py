"""Independent RES-908 amendment-v3 guided-events reference (stdlib only).

Implements the GUIDED_EVENTS_ALGORITHM list of evaluation/res908/make_spec_v3.py,
with the binding interpretation notes. Positions are 0-based row positions; every
reported identity is the sample_index at that position.
"""

import math

EVENT_ONSET_ID = "GUIDED_VERTICAL_MOVEMENT_ONSET_V1"
EVENT_REVERSAL_ID = "GUIDED_VERTICAL_COORDINATE_REVERSAL_V1"
EVENT_TERMINATION_ID = "GUIDED_VERTICAL_MOVEMENT_TERMINATION_V1"

T_A_RELATIVE = 4 * 2.0 ** -53  # T_A_EVENT_IDENTITY threshold relative bound (4u)


def _refused(code):
    return {"state": "REFUSED", "code": code}


def _crossings(v, thr, falling, a, b):
    """Positions p with a < p <= b where v crosses thr (FALLING or RISING)."""
    out = []
    for p in range(a + 1, b + 1):
        if falling:
            if v[p - 1] > thr and v[p] <= thr:
                out.append(p)
        elif v[p - 1] < thr and v[p] >= thr:
            out.append(p)
    return out


def guided_events_reference(sample_index, time_s, displacement_m, encoder_resolution_m, nominal_rate_hz):
    """Return a REFUSED dict or the COMPUTED guided-event identities."""
    n = len(displacement_m)
    q = float(encoder_resolution_m)
    rate = float(nominal_rate_hz)
    d = [float(x) for x in displacement_m]

    # Admission.
    for i in range(n - 1):
        if sample_index[i + 1] - sample_index[i] != 1:
            return _refused("EVENT_GAP_IN_RECORD")
    for i in range(n - 1):
        if not time_s[i + 1] > time_s[i]:
            return _refused("EVENT_TIMES_NOT_INCREASING")
    rest = round(0.5 * rate)
    k = math.ceil(0.010 * rate - 1e-9)
    if n < 2 * rest + 4 * k:
        return _refused("EVENT_RECORD_TOO_SHORT")

    # Rest windows.
    head = d[0:rest]
    tail = d[n - rest:n]
    p2p_s = max(head) - min(head)
    p2p_t = max(tail) - min(tail)
    quiet = 2 * q * (1 + 1e-9)
    if p2p_s > quiet or p2p_t > quiet:
        return _refused("EVENT_REST_WINDOW_NOT_QUIESCENT")
    mid_s = (max(head) + min(head)) / 2
    mid_t = (max(tail) + min(tail)) / 2
    th_s = p2p_s / 2 + 2 * q
    th_t = p2p_t / 2 + 2 * q
    th_r = 2 * q

    # Onset: merged FALLING(-thS) and RISING(+thS) crossings, first confirmed one.
    dev_s = [x - mid_s for x in d]
    cands = [(p, -1) for p in _crossings(dev_s, -th_s, True, rest - 1, n - 1)]
    cands += [(p, +1) for p in _crossings(dev_s, th_s, False, rest - 1, n - 1)]
    cands.sort(key=lambda c: (c[0], 0 if c[1] == -1 else 1))
    onset = None
    rejected = []
    for p, s in cands:
        ok = p + k - 1 <= n - 1 and all(
            (dev_s[j] <= -th_s) if s == -1 else (dev_s[j] >= th_s) for j in range(p, p + k)
        )
        if ok:
            onset = (p, s)
            break
        rejected.append(p)
    if onset is None:
        return _refused("EVENT_NO_CONFIRMED_ONSET")
    o, direction = onset
    # Upper bracket: start of the contiguous out-of-envelope run ending at O.
    onset_bracket_upper = o
    while onset_bracket_upper - 1 >= rest and abs(d[onset_bracket_upper - 1] - mid_s) > p2p_s / 2:
        onset_bracket_upper -= 1

    # Termination: crossings back inside, last one with p <= N-R is E.
    dev_t = [x - mid_t for x in d]
    if direction == -1:
        term_cross = _crossings(dev_t, -th_t, False, o, n - 1)
    else:
        term_cross = _crossings(dev_t, th_t, True, o, n - 1)
    term_cross = [p for p in term_cross if p <= n - rest]
    if not term_cross:
        return _refused("EVENT_NO_TERMINATION_CROSSING")
    e = term_cross[-1]
    for p in range(e, n - rest):
        inside = dev_t[p] > -th_t if direction == -1 else dev_t[p] < th_t
        if not inside:
            return _refused("EVENT_TERMINATION_NOT_CONFIRMED")
    term_lower = max(p for p in range(o, n - rest) if abs(d[p] - mid_t) > p2p_t / 2)

    # Reversal: extreme level over O..E, contiguous plateau, single extremum.
    window = d[o:e + 1]
    level = min(window) if direction == -1 else max(window)
    plateau = [p for p in range(o, e + 1) if d[p] == level]
    pa, pb = plateau[0], plateau[-1]
    if pb - pa + 1 != len(plateau):
        return _refused("EVENT_REVERSAL_PLATEAU_NOT_CONTIGUOUS")
    if direction == -1:
        shape_ok = all(d[p + 1] <= d[p] for p in range(o, pa)) and all(d[p + 1] >= d[p] for p in range(pb, e))
    else:
        shape_ok = all(d[p + 1] >= d[p] for p in range(o, pa)) and all(d[p + 1] <= d[p] for p in range(pb, e))
    if not shape_ok:
        return _refused("EVENT_REVERSAL_NOT_SINGLE_EXTREMUM")
    dev_r = [x - level for x in d]
    if direction == -1:
        rev_cross = _crossings(dev_r, th_r, False, pb, n - 1)
    else:
        rev_cross = _crossings(dev_r, -th_r, True, pb, n - 1)
    rev = None
    for p in rev_cross:
        if p + k - 1 <= n - 1 and all(
            (dev_r[j] >= th_r) if direction == -1 else (dev_r[j] <= -th_r) for j in range(p, p + k)
        ):
            rev = p
            break
    if rev is None:
        return _refused("EVENT_REVERSAL_NOT_CONFIRMED")

    def sid(pos):
        return sample_index[pos]

    return {
        "state": "COMPUTED",
        "direction": "DOWN" if direction == -1 else "UP",
        "rest_window_samples": rest,
        "confirmation_samples": k,
        "thresholds": {"onset": th_s, "termination": th_t, "reversal": th_r},
        "onset": {
            "crossing_previous": sid(o - 1),
            "crossing_at": sid(o),
            "declaration": sid(o + k - 1),
            "confirmation_first": sid(o),
            "confirmation_last": sid(o + k - 1),
            "bracket_lower": sid(rest - 1),
            "bracket_upper": sid(onset_bracket_upper),
        },
        "reversal": {
            "plateau_first": sid(pa),
            "plateau_last": sid(pb),
            "declaration": sid(rev + k - 1),
            "confirmation_first": sid(rev),
            "confirmation_last": sid(rev + k - 1),
            "bracket_lower": sid(pa - 1),
            "bracket_upper": sid(pb + 1),
        },
        "termination": {
            "crossing_previous": sid(e - 1),
            "crossing_at": sid(e),
            "declaration": sid(e),
            "confirmation_first": sid(e),
            "confirmation_last": sid(n - rest - 1),
            "bracket_lower": sid(term_lower),
            "bracket_upper": sid(n - rest),
        },
        "rejected_crossings": [sid(p) for p in rejected],
    }


def _close(a, b):
    return abs(a - b) <= T_A_RELATIVE * max(abs(a), abs(b))


def compare_guided_events(consumer_payload, reference):
    """Compare a consumer payload with a reference result under T_A_EVENT_IDENTITY."""
    mismatches = []
    if reference.get("state") != "COMPUTED":
        return {"status": "FAIL", "mismatches": [{"field": "reference_state", "consumer": None,
                                                 "reference": reference.get("code")}]}

    def check(field, got, want):
        if got != want:
            mismatches.append({"field": field, "consumer": got, "reference": want})

    def check_thr(field, got, want):
        if not isinstance(got, (int, float)) or not _close(float(got), float(want)):
            mismatches.append({"field": field, "consumer": got, "reference": want})

    try:
        params = consumer_payload["parameters"]
        check("rest_window_samples", params.get("rest_window_samples"), reference["rest_window_samples"])
        check("confirmation_samples", params.get("confirmation_samples"), reference["confirmation_samples"])
        thr = reference["thresholds"]
        check_thr("onset_threshold_m", params.get("onset_threshold_m"), thr["onset"])
        check_thr("termination_threshold_m", params.get("termination_threshold_m"), thr["termination"])
        check_thr("reversal_threshold_m", params.get("reversal_threshold_m"), thr["reversal"])

        events = consumer_payload["events"]
        check("event_count", len(events), 3)
        onset_c, rev_c, term_c = events[0], events[1], events[2]
        check("onset.direction", onset_c.get("direction"), reference["direction"])

        # (name, definition id, consumer event, reference block, consumer obs keys, reference obs keys)
        specs = [
            ("onset", EVENT_ONSET_ID, onset_c, reference["onset"],
             ("previous", "at"), ("crossing_previous", "crossing_at")),
            ("reversal", EVENT_REVERSAL_ID, rev_c, reference["reversal"],
             ("plateau_first", "plateau_last"), ("plateau_first", "plateau_last")),
            ("termination", EVENT_TERMINATION_ID, term_c, reference["termination"],
             ("previous", "at"), ("crossing_previous", "crossing_at")),
        ]
        for name, def_id, ev, ref, obs_c, obs_r in specs:
            check(f"{name}.event_definition_id", ev.get("event_definition_id"), def_id)
            br = ev["mathematical_event_bracket"]
            check(f"{name}.bracket_lower", br["lower"]["sample_index"], ref["bracket_lower"])
            check(f"{name}.bracket_upper", br["upper"]["sample_index"], ref["bracket_upper"])
            check(f"{name}.declaration", ev["declaration"]["sample_index"], ref["declaration"])
            check(f"{name}.confirmation_first", ev["confirmation"]["first"]["sample_index"],
                  ref["confirmation_first"])
            check(f"{name}.confirmation_last", ev["confirmation"]["last"]["sample_index"],
                  ref["confirmation_last"])
            oc = ev["observable_crossing"]
            check(f"{name}.observable_{obs_c[0]}", oc[obs_c[0]]["sample_index"], ref[obs_r[0]])
            check(f"{name}.observable_{obs_c[1]}", oc[obs_c[1]]["sample_index"], ref[obs_r[1]])
    except (KeyError, IndexError, TypeError) as exc:
        mismatches.append({"field": "payload_shape", "consumer": repr(exc), "reference": None})

    return {"status": "FAIL" if mismatches else "PASS", "mismatches": mismatches}
