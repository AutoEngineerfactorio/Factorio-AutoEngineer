"""Collision-resistant orthogonal pathfinding for belt/pipe geometries."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_grid_router import PathUnavailable, route_multiple, route_tiles


class GridRouterTests(unittest.TestCase):
    def test_routes_around_a_wall_without_collision(self):
        blocked = {(2, y) for y in range(-2, 3)}
        route = route_tiles((0, 0), (4, 0), blocked)
        self.assertEqual(route[0], (0, 0))
        self.assertEqual(route[-1], (4, 0))
        self.assertFalse(set(route) & blocked)
        for a, b in zip(route, route[1:]):
            self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)

    def test_separate_materials_do_not_share_tiles(self):
        result = route_multiple([
            ("item:ore", (0, 0), (5, 0)),
            ("fluid:water", (0, 2), (5, 2)),
        ], {(3, 2)})
        a, b = [set(r["tiles"]) for r in result["routes"]]
        self.assertFalse(a & b)
        self.assertEqual(result["live_buildability"], "not_verified")

    def test_blocked_endpoints_fail_closed(self):
        with self.assertRaises(PathUnavailable):
            route_tiles((0, 0), (4, 0), {(0, 0)})

    def test_unreachable_enclosure_fails_closed(self):
        with self.assertRaises(PathUnavailable):
            route_tiles((0, 0), (3, 0), {(1, 0), (-1, 0), (0, 1), (0, -1)})


if __name__ == "__main__":
    unittest.main()
