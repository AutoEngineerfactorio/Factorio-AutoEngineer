"""Input chest feeder geometry for multi-ingredient factories."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_input_supply import route_input_supplies
from blueprint_item_router import RoutingUnavailable


class InputSupplyTests(unittest.TestCase):
    def setUp(self):
        self.infra=[
            {"name":"belt","type":"transport-belt","size":{"width":1,"height":1},
             "placed_by":"belt-item","belt_speed":.03125},
            {"name":"arm","type":"inserter","size":{"width":1,"height":1},
             "placed_by":"arm-item","inserter_pickup_position":{"x":0,"y":-1},
             "inserter_drop_position":{"x":0,"y":1}},
            {"name":"crate","type":"container","size":{"width":1,"height":1},
             "placed_by":"crate-item"},
        ]
        self.ends=[
            {"kind":"input","material":"item:coal",
             "position":{"x":3.5,"y":-1.5}},
            {"kind":"input","material":"item:filtration-media",
             "position":{"x":-1.5,"y":3.5}},
        ]

    def test_two_independent_feed_chests(self):
        result=route_input_supplies(self.ends,{(3,-2),(-2,3)},
                                    self.infra,{"belt-item","arm-item","crate-item"},
                                    first_entity_number=10)
        self.assertEqual(len(result["entities"]),6)
        self.assertEqual(len(result["supplies"]),2)
        self.assertTrue(all(e["direction"]==12 for e in result["entities"]
                            if e["name"]=="arm"))
        self.assertEqual(result["inserter_transfer"],"not_verified")

    def test_collision_refused(self):
        with self.assertRaises(RoutingUnavailable):
            route_input_supplies(self.ends,{(2,-2)},self.infra,
                                 {"belt-item","arm-item","crate-item"},
                                 first_entity_number=1)


if __name__=="__main__":
    unittest.main()
