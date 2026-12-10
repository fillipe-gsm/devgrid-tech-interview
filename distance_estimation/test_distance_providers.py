import math
import unittest

import numpy as np

from distance_providers import EARTH_MEAN_RADIUS_MILES, haversine_distance_miles


class HaversineDistanceTests(unittest.TestCase):
    def test_identical_points_are_zero(self):
        distance = haversine_distance_miles(51.5, -0.1, 51.5, -0.1)
        self.assertEqual(float(distance), 0.0)

    def test_one_degree_at_equator(self):
        distance = haversine_distance_miles(0, 0, 0, 1)
        expected = 2 * math.pi * EARTH_MEAN_RADIUS_MILES / 360
        self.assertAlmostEqual(float(distance), expected, places=10)

    def test_symmetry(self):
        forward = haversine_distance_miles(51.5, -0.1, 48.85, 2.35)
        reverse = haversine_distance_miles(48.85, 2.35, 51.5, -0.1)
        self.assertAlmostEqual(float(forward), float(reverse), places=12)

    def test_vectorized_and_missing_values(self):
        distances = haversine_distance_miles(
            np.array([0.0, np.nan, 0.0]),
            np.array([0.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 0.0]),
            np.array([1.0, 1.0, 0.0]),
        )
        self.assertEqual(distances.shape, (3,))
        self.assertGreater(distances[0], 0)
        self.assertTrue(np.isnan(distances[1]))
        self.assertEqual(distances[2], 0)

    def test_out_of_range_coordinates_are_missing(self):
        distance = haversine_distance_miles(91, 0, 0, 0)
        self.assertTrue(np.isnan(distance))


if __name__ == "__main__":
    unittest.main()
