"""Regression against archived, observed Pyanodons 2.1.23 machine geometry.

The archived g16 snapshot predates reference mod additions and is suitable for
offline geometry verification only, not live research/buildability claims.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from blueprint_design_engine import generate_draft  # noqa: E402
from qt_save_catalog_cache import read_save_catalog  # noqa: E402


class ObservedMultiMaterialPyanodonsTests(unittest.TestCase):
    def test_archived_hpf_two_inputs_two_outputs_export(self):
        directory = (ROOT / ".local/factorio-profiles/pyanodons-2-1-23"
                     / "script-output/autoengineer/catalog/9464-519638285/g16")
        if not (directory / "complete.json").exists():
            self.skipTest("Local archived pY catalog absent")
        frame = read_save_catalog(directory, game_version="2.1.23")
        self.assertIsNotNone(frame)
        assert frame is not None
        caps = frame["capabilities"]
        recipe = next(r for r in caps["recipes"] if r["name"] == "coal-phenol")
        machine = next(m for m in caps["machines"] if m["name"] == "hpf")
        self.assertEqual(machine["size"], {"width": 7, "height": 7})
        infrastructure = (
            {"name": "transport-belt", "type": "transport-belt",
             "size": {"width": 1, "height": 1},
             "placed_by": "belt-item", "belt_speed": .03125},
            {"name": "inserter", "type": "inserter",
             "size": {"width": 1, "height": 1}, "placed_by": "inserter-item",
             "inserter_pickup_position": {"x": 0, "y": -1},
             "inserter_drop_position": {"x": 0, "y": 1}},
            {"name": "steel-chest", "type": "container",
             "size": {"width": 1, "height": 1}, "placed_by": "chest-item"},
        )
        plan = {"recipe": recipe, "machine": machine, "status": "estimated",
                "machine_count": 1, "target": {"name": "phenol"},
                "source_fingerprint": "archived-g16-offline-fixture",
                "game_version": "2.1.23"}
        result = generate_draft(plan, infrastructure=infrastructure,
                                available_items=frozenset({"belt-item", "inserter-item", "chest-item"}))
        self.assertEqual(result["routing_preflight"]["status"],
                         "separate_item_taps_geometry_only")
        self.assertEqual(result["geometry_preflight"]["status"], "geometry_validated")
        self.assertEqual(len(result["routing_preflight"]["endpoints"]), 4)
        self.assertEqual(result["routing_preflight"]["output_storage"]["status"],
                         "separate_output_storage_geometry_only")
        self.assertEqual(len(result["routing_preflight"]["output_storage"]["stores"]), 2)
        self.assertEqual(result["routing_preflight"]["input_supply"]["status"],
                         "separate_input_supplies_geometry_only")
        self.assertEqual(len(result["routing_preflight"]["input_supply"]["supplies"]), 2)
        self.assertEqual({p["material"] for p in result["routing_preflight"]["endpoints"]},
                         {"item:coal", "item:filtration-media", "item:coke", "item:phenol"})
        self.assertEqual(result["status"], "draft_spatial_plan_validated")


if __name__ == "__main__":
    unittest.main()
