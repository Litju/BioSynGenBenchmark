"""MODEL_REFERENCE_NOISELESS_V1: the producer's declared spatial FORCE instrument model with noise and ADC removed.

Applied inside the evaluator in the protected phase to the protected latent per-plate loads. It imports the
producer's own functions (no reimplementation of binning or the filter design):

    biosyngen.spatial.force_acquisition.analog_bin_average   (constant-per-step bin average, file:31)
    biosyngen.spatial.force_acquisition.ANALOG_RATE_HZ, CUTOFF_HZ
    biosyngen.i1.instruments.butterworth2_coefficients      (2nd-order causal design)

The per-sample filter loop and the interpolation are the two lines of acquire_force that run before noise
and ADC (force_acquisition.py:65-67 and :78). They are called with the same arguments. Noise is 0 and the ADC
is not applied. Sampling uses the protected TRUE force instants, not nominal times.

INFORMATIONAL_NOT_CLAIMED: the latent-versus-model discrepancy below is reported for context only. It is not a
verdict and it does not change any comparison.

Imports the producer code; this module is part of the BioSynGen repository, so no Plate2Bar code is imported.
"""

from bisect import bisect_right

import numpy as np
from scipy.signal import lfilter, lfilter_zi

from biosyngen.i1.instruments import butterworth2_coefficients
from biosyngen.spatial.force_acquisition import ANALOG_RATE_HZ, CUTOFF_HZ, analog_bin_average

NAME = "MODEL_REFERENCE_NOISELESS_V1"
CODE_REFS = [
    "biosyngen/spatial/force_acquisition.py:31-46 (analog_bin_average: constant-per-step bin average, imported)",
    "biosyngen/spatial/force_acquisition.py:65-67 (CUTOFF_HZ Butterworth, lfilter_zi initial state, causal filter; mirrored call)",
    "biosyngen/spatial/force_acquisition.py:78 (np.interp of the filtered model at each sample instant; noise and ADC omitted)",
    "biosyngen/i1/instruments.py:181 (butterworth2_coefficients, imported)",
    "scripts/export_spatial_hold_observations.py:46,49-52 (times, routing, latent loads = -force_on_plate_world_n[side][2])",
]


def noiseless_force_model(edges_s, loads_n, instants_s):
    """Noiseless filtered FORCE model at the given true instants, per plate.

    edges_s: frame times (len n+1). loads_n: latent [left, right] per interval (len n), as the producer writes them.
    instants_s: protected true FORCE sample times. Returns {'left': [...], 'right': [...]}, floats (N).
    """
    bins, analog = analog_bin_average(list(edges_s), [list(x) for x in loads_n])
    b, a = butterworth2_coefficients(CUTOFF_HZ, ANALOG_RATE_HZ)
    initial = lfilter_zi(b, a)
    filtered = [lfilter(b, a, channel, zi=initial * channel[0])[0] for channel in analog.T]
    return {plate: [float(np.interp(t, bins, channel)) for t in instants_s]
            for plate, channel in (("left", filtered[0]), ("right", filtered[1]))}


def latent_piecewise(edges_s, loads_n, instants_s):
    """Latent load held constant over each interval, sampled at the instants (informational only)."""
    out = {"left": [], "right": []}
    for t in instants_s:
        j = min(max(bisect_right(edges_s, t) - 1, 0), len(loads_n) - 1)
        out["left"].append(float(loads_n[j][0]))
        out["right"].append(float(loads_n[j][1]))
    return out


def _trapz(times, values):
    total = 0.0
    for k in range(len(times) - 1):
        total += (times[k + 1] - times[k]) * (values[k] + values[k + 1]) / 2
    return total


def informational_discrepancy(model, latent, native_times):
    """INSTRUMENT_MODEL_DISCREPANCY_INFORMATIONAL: model minus latent, mean and integral, per plate and total.

    Reported only. Never a verdict, never used in a threshold.
    """
    n = len(model["left"])
    series = {
        "left": (model["left"], latent["left"]),
        "right": (model["right"], latent["right"]),
        "total": ([a + b for a, b in zip(model["left"], model["right"])],
                  [a + b for a, b in zip(latent["left"], latent["right"])]),
    }
    out = {"label": "INSTRUMENT_MODEL_DISCREPANCY_INFORMATIONAL", "verdict": "NONE_NOT_A_CHECK"}
    for name, (m, l) in series.items():
        out[name] = {"mean_model_minus_latent_N": sum(m) / n - sum(l) / n,
                     "integral_model_minus_latent_N_s": _trapz(native_times, m) - _trapz(native_times, l)}
    return out
