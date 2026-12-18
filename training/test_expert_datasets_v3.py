"""Deterministic dataset quality gates without loading Factorio or modifying saves."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training"))
from dataset_v3_core import math_example, route_example, shortest_path  # noqa: E402

OUT = ROOT / ".local/factorio-training/v3-expert"


class DatasetQualityTests(unittest.TestCase):
    def test_route_solver_250_samples(self):
        for i in range(250):
            case = route_example(i)
            grid = case["input"]
            path = [tuple(x) for x in case["output"]["path"]]
            blocked = {tuple(x) for x in grid["blocked"]}
            self.assertEqual(path[0], tuple(grid["start"]))
            self.assertEqual(path[-1], tuple(grid["goal"]))
            self.assertTrue(all(p not in blocked for p in path))
            self.assertTrue(all(abs(a[0]-b[0])+abs(a[1]-b[1]) == 1
                                for a,b in zip(path,path[1:])))
            best = shortest_path(grid["width"],grid["height"],blocked,path[0],path[-1])
            self.assertEqual(len(best),len(path))

    def test_math_basics(self):
        profile = {"profile_id":"sample", "game_version":"2.1.23",
                   "source_fingerprint":"sample"}
        recipe = {"name":"sample-recipe","category":"crafting","crafting_time":2,
                  "ingredients":[{"name":"iron","amount":3}],
                  "products":[{"name":"gear","amount":2}]}
        machine = {"name":"assembler","crafting_speed":1,"energy_usage":1000}
        example = math_example(profile,recipe,machine,recipe["products"][0],10)
        self.assertEqual(example["minimum_machine_count"],10)
        self.assertEqual(example["inputs_per_second"]["iron"],15)
        self.assertEqual(example["products_per_second"]["gear"],10)
        self.assertEqual(example["theoretical_active_power_watts"],10000)

    def test_all_files_counts_unique_and_no_fake_evidence(self):
        manifest = json.loads((OUT/"manifest.json").read_text(encoding="utf-8"))
        global_splits = {}
        for name, count in manifest["counts"].items():
            rows = OUT / (name + ".jsonl")
            seen = set()
            with rows.open(encoding="utf-8") as f:
                for raw in f:
                    item = json.loads(raw)
                    self.assertNotIn(item["id"], seen, f"{name} duplicate")
                    seen.add(item["id"])
                    self.assertNotEqual(item.get("training_approved"),True)
                    group = item["group_id"]
                    prev = global_splits.setdefault(group,item["split"])
                    self.assertEqual(prev,item["split"],"group leaked between splits")
                    if name in ("routing_geometry","repair_cases","autonomous_trajectories"):
                        self.assertFalse(item.get("physically_verified",False))
                        self.assertFalse(item.get("physical_test_passed",False))
                    if name=="benchmark_queue":
                        self.assertEqual(item["status"],"pending_not_run")
            self.assertEqual(len(seen),count)


    def test_blueprint_reference_split_alignment(self):
        source = ROOT / ".local/factorio-training/v2-reference/reference.jsonl"
        original = {}
        with source.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                original[row["blueprint_id"]] = row["split"].replace("_candidate", "")
        for name in ("blueprint_problem_tasks", "advanced_logistics", "benchmark_queue"):
            with (OUT/(name+".jsonl")).open(encoding="utf-8") as stream:
                for line in stream:
                    row = json.loads(line)
                    key = row.get("reference_blueprint_id") or row.get("blueprint_id")
                    self.assertEqual(row["split"], original[key], (name, key))

    def test_reference_files_unchanged(self):
        path = ROOT / ".local/factorio-training/v2-reference/manifest.json"
        reference = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(reference["total"],78759)


if __name__ == "__main__":
    unittest.main()
