"""Isolated output chest taps preserve both materials and reject collisions."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_item_router import RoutingUnavailable
from blueprint_output_storage import route_output_storage


class StorageRoutingTests(unittest.TestCase):
    def setUp(self):
        self.infrastructure = [
            {"name":"belt","type":"transport-belt","size":{"width":1,"height":1},
             "placed_by":"belt-item","belt_speed":0.03125},
            {"name":"arm","type":"inserter","size":{"width":1,"height":1},
             "placed_by":"arm-item",
             "inserter_pickup_position":{"x":0,"y":-1},
             "inserter_drop_position":{"x":0,"y":1}},
            {"name":"crate","type":"container","size":{"width":1,"height":1},
             "placed_by":"crate-item"},
        ]
        self.available={"belt-item","arm-item","crate-item"}
        self.outputs=[
            {"kind":"output","material":"item:coke",
             "position":{"x":3.5,"y":8.5}},
            {"kind":"output","material":"item:phenol",
             "position":{"x":8.5,"y":3.5}},
        ]

    def test_separate_chests_per_product(self):
        result=route_output_storage(self.outputs,{(3,8),(8,3)},
                                    self.infrastructure,self.available,
                                    first_entity_number=10)
        self.assertEqual(len(result["entities"]),6)
        self.assertEqual({x["material"] for x in result["stores"]},
                         {"item:coke","item:phenol"})
        self.assertEqual({x["name"] for x in result["entities"]},
                         {"belt","arm","crate"})
        self.assertEqual(result["chest_collection"],"not_verified")
        self.assertTrue(all(row["direction"] == 12
                            for row in result["entities"] if row["name"] == "arm"))

    def test_northbound_output_storage_keeps_direction(self):
        source = {"kind": "output", "material": "item:water-barrel",
                  "position": {"x": 10.5, "y": 10.5},
                  "direction": 0}
        out = route_output_storage([source], {(10, 10)},
                                   self.infrastructure, self.available,
                                   first_entity_number=20)
        belt, arm, chest = out["entities"]
        self.assertEqual((belt["position"]["x"], belt["position"]["y"]),
                         (10.5, 9.5))
        self.assertEqual(belt["direction"], 0)
        self.assertEqual(arm["direction"], 8)
        self.assertEqual((chest["position"]["x"], chest["position"]["y"]),
                         (10.5, 7.5))

    def test_collision_refused(self):
        with self.assertRaises(RoutingUnavailable):
            route_output_storage(self.outputs,{(4,8)},
                                 self.infrastructure,self.available,
                                 first_entity_number=10)

    def test_storage_prototype_required(self):
        with self.assertRaises(RoutingUnavailable):
            route_output_storage(self.outputs,set(),self.infrastructure,
                                 {"belt-item","arm-item"},first_entity_number=10)


if __name__=="__main__":
    unittest.main()
