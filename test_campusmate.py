
import unittest

from database import (
    initialize_app_database,
    get_locations,
    get_paths,
)
from navigation import find_route


class TestCampusMateNavigation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        initialize_app_database()

    def test_locations_exist(self):
        locations = get_locations()

        self.assertGreater(
            len(locations),
            0,
            "The database should contain campus locations."
        )

    def test_demo_paths_exist(self):
        paths = get_paths()

        self.assertGreater(
            len(paths),
            0,
            "The database should contain demonstration paths."
        )

    def test_route_between_connected_locations(self):
        result = find_route(
            "Main Gate",
            "Computer Science Lab"
        )

        self.assertNotIn(
            "error",
            result,
            f"Route calculation failed: {result}"
        )

        self.assertEqual(
            result["route"][0],
            "Main Gate"
        )

        self.assertEqual(
            result["route"][-1],
            "Computer Science Lab"
        )

        self.assertEqual(
            result["distance"],
            130.0
        )

    def test_same_start_and_destination(self):
        result = find_route(
            "Main Gate",
            "Main Gate"
        )

        if "error" not in result:
            self.assertEqual(
                result["route"],
                ["Main Gate"]
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
