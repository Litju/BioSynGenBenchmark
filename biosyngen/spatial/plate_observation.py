"""Resolved-contact observation on declared horizontal world-XY plate surfaces."""

from dataclasses import dataclass
import math

import numpy as np


PLATE_CONTRACT = "BSMB-SPATIAL-PLATE-ROUTING-1.0"


class ObservationRefused(ValueError):
    """The requested spatial observation has no admissible evidence."""


@dataclass(frozen=True)
class PlateSurface:
    plate_id: str
    geom: str
    x_extent_m: tuple[float, float]
    y_extent_m: tuple[float, float]

    def __post_init__(self):
        for lower, upper in (self.x_extent_m, self.y_extent_m):
            if not math.isfinite(lower) or not math.isfinite(upper) or lower >= upper:
                raise ObservationRefused("INVALID_PLATE_EXTENT")
        if not self.plate_id or not self.geom:
            raise ObservationRefused("INVALID_PLATE_IDENTITY")

    def contains(self, x, y):
        return (self.x_extent_m[0] <= x <= self.x_extent_m[1]
                and self.y_extent_m[0] <= y <= self.y_extent_m[1])


def route_contacts(contacts, plates, *, system_bodies, foot_bodies):
    """Route the solver's force on geom2 to a plate and chosen system.

    The named support geom supplies the horizontal surface. A MuJoCo contact
    point is a midpoint, so only its horizontal projection identifies the
    footprint. The physical force on the plate is opposite the upward
    reaction used for a conventional positive-up FORCE channel.
    """
    if not plates or len({plate.plate_id for plate in plates}) != len(plates):
        raise ObservationRefused("PLATE_IDENTITIES_MISSING_OR_DUPLICATE")
    if not system_bodies or not foot_bodies <= system_bodies:
        raise ObservationRefused("INVALID_SYSTEM_MEMBERSHIP")
    load = {plate.plate_id: np.zeros(3) for plate in plates}
    foot_reaction = {plate.plate_id: np.zeros(3) for plate in plates}
    external_contact = np.zeros(3)
    uninstrumented_contact = np.zeros(3)
    uninstrumented_foot = np.zeros(3)
    for contact in contacts:
        point = np.asarray(contact["point"], dtype=float)
        force2 = np.asarray(contact["force_on_body2"], dtype=float)
        if any(vec.shape != (3,) or not np.isfinite(vec).all() for vec in (point, force2)):
            raise ObservationRefused("NONFINITE_OR_MALFORMED_CONTACT")
        if not np.any(force2):
            continue
        g1, g2 = contact["geom1"], contact["geom2"]
        b1, b2 = contact["body1"], contact["body2"]
        reaction = (int(b2 in system_bodies) - int(b1 in system_bodies)) * force2
        external_contact += reaction
        matches = [plate for plate in plates if plate.geom in (g1, g2) and plate.contains(*point[:2])]
        if len(matches) > 1:
            raise ObservationRefused("AMBIGUOUS_PLATE_CONTACT")
        if not matches:
            uninstrumented_contact += reaction
            if (b1 in foot_bodies and b2 not in system_bodies
                    or b2 in foot_bodies and b1 not in system_bodies):
                uninstrumented_foot += reaction
            continue
        plate = matches[0]
        if (g1 == g2 or point[0] in plate.x_extent_m or point[1] in plate.y_extent_m):
            raise ObservationRefused("AMBIGUOUS_PLATE_CONTACT")
        on_plate, other_body = (-force2, b2) if g1 == plate.geom else (force2, b1)
        if on_plate[2] > 0:
            raise ObservationRefused("PLATE_FORCE_DIRECTION_INADMISSIBLE")
        load[plate.plate_id] += on_plate
        if other_body in foot_bodies:
            foot_reaction[plate.plate_id] -= on_plate
    return {
        "force_on_plate_world_n": {key: value.tolist() for key, value in load.items()},
        "foot_reaction_world_n": {key: value.tolist() for key, value in foot_reaction.items()},
        "system_external_contact_world_n": external_contact.tolist(),
        "system_uninstrumented_contact_world_n": uninstrumented_contact.tolist(),
        "uninstrumented_foot_reaction_world_n": uninstrumented_foot.tolist(),
    }


def interval_impulse(edges_s, interval_force_world_n):
    """Integrate declared interval-average forces on [edge_i, edge_i+1)."""
    edges = np.asarray(edges_s, dtype=float)
    force = np.asarray(interval_force_world_n, dtype=float)
    if edges.ndim != 1 or len(edges) < 2:
        raise ObservationRefused("INVALID_FORCE_INTERVAL_LEDGER")
    durations = np.diff(edges)
    if (force.shape != (len(durations), 3)
            or not np.isfinite(durations).all() or np.any(durations <= 0) or not np.isfinite(force).all()):
        raise ObservationRefused("INVALID_FORCE_INTERVAL_LEDGER")
    return (durations @ force).tolist()
