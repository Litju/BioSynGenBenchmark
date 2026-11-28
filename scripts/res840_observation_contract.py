"""Registered development cases and disposition authority for RES-840."""

import math
import re
import subprocess

from biosyngen_benchmark.paired_source import require

HOLD = "RECEIVING_HOLD_QUALIFIED"
RELEASE = "finger_release_at_1s"
REFUSED = "NUMERICAL_NOT_QUALIFIED"
STATIC_CERTIFIED = "STATIC_EQUILIBRIUM_CERTIFIED"
CASES = {
    "nominal_0p3s_red_window": HOLD,
    "bar_push_40N_50ms": HOLD,
    "pelvis_push_60N_100ms": HOLD,
    RELEASE: REFUSED,
}


def checkout_source():
    return {key: subprocess.check_output(["git", "rev-parse", ref], text=True).strip()
            for key, ref in (("commit", "HEAD"), ("tree", "HEAD^{tree}"))}


def require_revision(source):
    require(isinstance(source, dict) and set(source) == {"commit", "tree"}
            and all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value)
                    for value in source.values()), "SPATIAL_REVISION_INVALID")


def require_cases(cases):
    require(len(cases) == len(CASES) and {row["case"] for row in cases} == set(CASES),
            "SPATIAL_REGISTERED_CASE_INVENTORY_MISMATCH")
    for case in cases:
        require(case["mechanics"] == CASES[case["case"]], "SPATIAL_REGISTERED_MECHANICS_MISMATCH")


def require_observation_dispositions(cases):
    require_cases(cases)
    for row in cases:
        require(row["source"] == "PASS" and row["clock"] == "BOUNDED_CAPTURE_MAPPING"
                and row["force"] == "INDEPENDENT_TRANSDUCER_REPLAY_PASS"
                and row.get("static_equilibrium") == STATIC_CERTIFIED
                and row["derived_vertical"] == "MODEL_INTERVAL_CONTAINS_REFERENCE"
                and row["gaps"] == {"force": 0, "lpt": 0}, "SPATIAL_REGISTERED_OBSERVATION_MISMATCH")
        impulses = row["plate_impulses_N_s"]
        require(len(impulses) == 2 and all(math.isfinite(value) and value > 0 for value in impulses),
                "SPATIAL_PLATFORM_IMPULSE_INVALID")
