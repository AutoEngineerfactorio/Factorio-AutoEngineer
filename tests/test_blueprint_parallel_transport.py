"""Regression contracts for physical parallel-belt generation."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from blueprint_parallel_transport import (  # noqa: E402
    ParallelTransportUnavailable,
    build_parallel_transport,
)


class ParallelTransportTests(unittest.TestCase):
    """Physical lanes use observed prototypes and remain collision free."""

    def setUp(self) -> None:
        self.infrastructure = [
            {"name": "fast-belt", "type": "transport-belt", "belt_speed": 0.03125,
             "size": {"width": 1, "height": 1}, "placed_by": "belt-item"},
            {"name": "splitter", "type": "splitter",
             "size": {"width": 2, "height": 1}, "placed_by": "splitter-item"},
            {"name": "underground", "type": "underground-belt",
             "type_detail": "input", "max_distance": 8,
             "size": {"width": 1, "height": 1}, "placed_by": "underground-item"},
            {"name": "underground-output", "type": "underground-belt",
             "type_detail": "output", "max_distance": 8,
             "size": {"width": 1, "height": 1}, "placed_by": "underground-item"},
        ]
        self.available = {"belt-item", "splitter-item", "underground-item"}

    def test_two_lanes_cannot_merge_into_single_belt_endpoint(self) -> None:
        with self.assertRaisesRegex(ParallelTransportUnavailable,
                                    "distinct destination"):
            build_parallel_transport(
                source=(2, 0), targets=[(10, 0)], lane_count=2,
                infrastructure=self.infrastructure,
                available_items=self.available,
                occupied=set(), first_entity_number=1)

    def test_multiple_consumers_receive_independent_lanes(self) -> None:
        result = build_parallel_transport(
            source=(2, 0), targets=[(10, 0), (10, 4)], lane_count=2,
            infrastructure=self.infrastructure,
            available_items=self.available,
            occupied=set(), first_entity_number=10)
        self.assertEqual(len(result["lanes"]), 2)
        self.assertEqual({tuple(lane["target"]) for lane in result["lanes"]},
                         {(10, 0), (10, 4)})

    def test_underground_pair_replaces_surface_segment(self) -> None:
        infra = [r for r in self.infrastructure
                 if r["type"] != "underground-belt"]
        infra.extend([
            {"name": "underground", "type": "underground-belt",
             "type_detail": mode, "max_distance": 8,
             "size": {"width": 1, "height": 1},
             "placed_by": "underground-item"}
            for mode in ("input", "output")
        ])
        result = build_parallel_transport(
            source=(2, 0), targets=[(12, 0), (12, 5)], lane_count=2,
            infrastructure=infra, available_items=self.available,
            occupied=set(), first_entity_number=1)
        ends = [e for e in result["entities"] if e["name"] == "underground"]
        self.assertEqual(len(ends), result["underground_belt_count"])
        self.assertGreaterEqual(len(ends), 2)
        self.assertEqual(sum(e.get("type") == "input" for e in ends),
                         sum(e.get("type") == "output" for e in ends))
        cells = [(int(e["position"]["x"]), int(e["position"]["y"]))
                 for e in result["entities"]]
        self.assertEqual(len(cells), len(set(cells)))

    def test_missing_observed_splitter_is_refused(self) -> None:
        with self.assertRaises(ParallelTransportUnavailable):
            build_parallel_transport(
                source=(0, 0), targets=[(8, 0)], lane_count=2,
                infrastructure=self.infrastructure,
                available_items={"belt-item", "underground-item"},
                occupied=set(), first_entity_number=1)


if __name__ == "__main__":
    unittest.main()
