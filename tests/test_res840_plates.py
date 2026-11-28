import unittest

try:
    import numpy
except ImportError:
    numpy = None

if numpy is not None:
    from biosyngen.spatial.plate_observation import (
        ObservationRefused, PlateSurface, interval_impulse, route_contacts,
    )


def support(x, body, force, *, reverse=False, geom="floor"):
    return {"point": [x, 0, -0.001], "geom1": "shoe" if reverse else geom,
            "geom2": geom if reverse else "shoe", "body1": body if reverse else "world",
            "body2": "world" if reverse else body, "force_on_body2": [0, 0, -force if reverse else force]}


@unittest.skipIf(numpy is None, "NumPy required for spatial observation")
class SpatialPlateTest(unittest.TestCase):
    def setUp(self):
        self.plates = (PlateSurface("left", "floor", (-2, 0), (-1, 1)),
                       PlateSurface("right", "floor", (0, 2), (-1, 1)))

    def route(self, *contacts):
        return route_contacts(contacts, self.plates,
                              system_bodies={"left_foot", "right_foot", "bar"},
                              foot_bodies={"left_foot", "right_foot"})

    def test_asymmetric_load_and_reversed_geom_sign(self):
        result = self.route(support(-1, "left_foot", 300), support(1, "right_foot", 700, reverse=True))
        self.assertEqual(result["force_on_plate_world_n"], {"left": [0, 0, -300], "right": [0, 0, -700]})
        self.assertEqual(result["system_external_contact_world_n"], [0, 0, 1000])
        self.assertEqual(result["foot_reaction_world_n"], {"left": [0, 0, 300], "right": [0, 0, 700]})

    def test_transfer_and_release_route_by_surface_location(self):
        # The same foot moves between plates. Empty contact yields a zero trace.
        frames = [self.route(support(-1, "left_foot", 400)),
                  self.route(support(1, "left_foot", 200)), self.route()]
        self.assertEqual([f["foot_reaction_world_n"]["left"][2] for f in frames], [400, 0, 0])
        self.assertEqual([f["foot_reaction_world_n"]["right"][2] for f in frames], [0, 200, 0])
        total = [f["system_external_contact_world_n"] for f in frames]
        self.assertEqual(interval_impulse([0, 0.125, 0.375, 0.5], total), [0, 0, 100])
        with self.assertRaisesRegex(ObservationRefused, "INVALID_FORCE_INTERVAL_LEDGER"):
            interval_impulse([0, 0.125, 0.125, 0.5], total)

    def test_uninstrumented_or_nonfoot_contact_is_not_foot_force(self):
        result = self.route(support(3, "left_foot", 100), support(-1, "bar", 60),
                            support(-1, "right_foot", 30, geom="rack"))
        self.assertEqual(result["system_uninstrumented_contact_world_n"], [0, 0, 130])
        self.assertEqual(result["uninstrumented_foot_reaction_world_n"], [0, 0, 130])
        self.assertEqual(result["force_on_plate_world_n"]["left"], [0, 0, -60])
        self.assertEqual(result["foot_reaction_world_n"]["left"], [0, 0, 0])
        self.assertEqual(result["system_external_contact_world_n"], [0, 0, 190])

    def test_boundary_and_wrong_sign_refuse(self):
        with self.assertRaisesRegex(ObservationRefused, "AMBIGUOUS_PLATE_CONTACT"):
            self.route(support(0, "left_foot", 10))
        with self.assertRaisesRegex(ObservationRefused, "PLATE_FORCE_DIRECTION_INADMISSIBLE"):
            self.route(support(-1, "left_foot", -10))
