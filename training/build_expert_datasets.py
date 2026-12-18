"""Build AutoEngineer's eleven additional datasets from observed game snapshots,
synthetic solvable problems, source references and existing test evidence.

Never runs Factorio, changes saves, asserts live throughput, or approves external
artwork/designs for model training. Outputs are atomic per dataset.
"""
import argparse
import gzip
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from dataset_v3_core import (
    compatible,
    eligible,
    fault_example,
    math_example,
    route_example,
    row_id,
    split_for,
)

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
OUT = LOCAL / "factorio-training" / "v3-expert"
CATALOG = LOCAL / "catalog-cache"
REFERENCE = LOCAL / "factorio-training/v2-reference/reference.jsonl"
SMOKE = LOCAL / "phase-d-physical-smoke"
TARGETS = {
    "production_math": 10000,
    "routing_geometry": 10000,
    "blueprint_problem_tasks": 5000,
    "repair_cases": 5000,
    "autonomous_trajectories": 2000,
    "research_progression": 5000,
    "advanced_logistics": 5000,
    "space_age_modded": 5000,
    "optimization_preferences": 2000,
    "benchmark_queue": 500,
}


class Store:
    def __init__(self, root):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.handles = {}
        self.counts = Counter()
        self.splits = defaultdict(Counter)

    def emit(self, name, value, group, split_override=None):
        payload = dict(value)
        payload["id"] = row_id(name, payload)
        payload["split"] = split_override or split_for(group)
        payload["group_id"] = row_id("group", str(group))[:20]
        payload.setdefault("training_approved", False)
        payload.setdefault("expert_rated", False)
        payload.setdefault("physical_test_passed", False)
        if name not in self.handles:
            self.handles[name] = (self.root / (name + ".jsonl")).open("w", encoding="utf-8")
        self.handles[name].write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.counts[name] += 1
        self.splits[name][payload["split"]] += 1

    def close(self):
        for handle in self.handles.values():
            handle.close()


def profiles():
    observed = []
    for path in sorted(CATALOG.rglob("*.json.gz")):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                top = json.load(stream)
            c = top["capabilities"]
            if not c.get("recipes") or not c.get("machines"):
                continue
            profile_id = row_id("observed-profile",
                                [c.get("source_fingerprint"), path.name])[:16]
            observed.append({
                "profile_id": profile_id,
                "game_version": c.get("game_version"),
                "source_fingerprint": c.get("source_fingerprint"),
                "source_path": str(path.relative_to(ROOT)),
                "mods": sorted(str(x) for x in c.get("enabled_content", [])),
                "recipes": c["recipes"],
                "machines": c["machines"],
                "infrastructure": c.get("infrastructure", []),
                "research": c.get("research", []),
                "truncated": c.get("truncated", True),
            })
        except (OSError, KeyError, ValueError, TypeError) as error:
            print("SKIPPED bad cache", path, error, flush=True)
    return observed


def mechanics_and_math(store, observed):
    math_pool, research_pool, rank_pool, mod_pool = [], [], [], []
    for profile in observed:
        pid = profile["profile_id"]
        store.emit("mechanics_catalog", {
            "task": "profile_manifest",
            "profile_id": pid, "game_version": profile["game_version"],
            "source_fingerprint": profile["source_fingerprint"],
            "source": profile["source_path"], "mods": profile["mods"],
            "recipe_count": len(profile["recipes"]),
            "machine_count": len(profile["machines"]),
            "research_state": profile["research"],
            "truncated": profile["truncated"],
            "evidence_tier": "observed_catalog_snapshot",
            "scope": "observed_only_not_all_prototypes"
        }, "profile:"+pid)
        for machine in profile["machines"]:
            store.emit("mechanics_catalog", {
                "task":"machine_prototype",
                "profile_id":pid, "game_version":profile["game_version"],
                "source":profile["source_path"],
                "machine": machine,
                "evidence_tier":"observed_catalog_snapshot"
            }, pid+":machine:"+str(machine.get("name")))
        for recipe in profile["recipes"]:
            name = recipe.get("name")
            if not isinstance(name, str):
                continue
            group = pid+":recipe:"+name
            store.emit("mechanics_catalog", {
                "task": "recipe_prototype",
                "profile_id": pid, "game_version": profile["game_version"],
                "source": profile["source_path"], "recipe": recipe,
                "evidence_tier": "observed_catalog_snapshot"
            }, group)
            unlock = recipe.get("unlock_technologies") or []
            if unlock:
                research_pool.append((profile, recipe, unlock))
            if "space-age" in " ".join(profile["mods"]).lower() or len(profile["recipes"]) > 8000:
                mod_pool.append((profile, recipe))
            if not eligible(recipe):
                continue
            candidates = compatible(recipe, profile["machines"])
            if not candidates:
                continue
            candidates.sort(key=lambda m: (m["name"], m["crafting_speed"]))
            math_pool.append((profile, recipe, candidates))
            if len(candidates) >= 2:
                rank_pool.append((profile, recipe, candidates))
    # Sample deterministically across all observed profiles and recipe families.
    rng = random.Random(20261101)
    rng.shuffle(math_pool)
    seen_math = set()
    i = 0
    while len(seen_math) < TARGETS["production_math"]:
        profile, recipe, machines = math_pool[i % len(math_pool)]
        machine = machines[(i // len(math_pool)) % len(machines)]
        product = recipe["products"][i % len(recipe["products"])]
        target = [0.5,1,2,3,5,10,15,30,60,120][(i // 7) % 10]
        target *= 1 + (i // len(math_pool)) * 0.013
        payload = math_example(profile, recipe, machine, product, round(target, 6))
        key = row_id("math_unique", [profile["profile_id"], recipe["name"],
                                     machine["name"], product["name"], round(target, 6)])
        i += 1
        if key in seen_math:
            continue
        seen_math.add(key)
        store.emit("production_math", payload,
                   profile["profile_id"]+":"+recipe["name"])
    rng.shuffle(research_pool)
    for i in range(TARGETS["research_progression"]):
        profile, recipe, unlocks = research_pool[i % len(research_pool)]
        store.emit("research_progression", {
            "task":"check_recipe_research_gate",
            "profile_id":profile["profile_id"],
            "game_version":profile["game_version"],
            "recipe":recipe["name"], "recipe_enabled_at_snapshot":recipe.get("enabled"),
            "unlock_technology_states":unlocks,
            "known_catalog_research":profile["research"],
            "result":"observed_lock_facts_only",
            "prerequisite_graph_complete":False,
            "evidence_tier":"observed_catalog_snapshot"
        }, profile["profile_id"]+":"+recipe["name"])
    return rank_pool, mod_pool


def make_preferences_and_modded(store, rank_pool, mod_pool):
    rng = random.Random(1797)
    rng.shuffle(rank_pool)
    for i in range(TARGETS["optimization_preferences"]):
        profile, recipe, machines = rank_pool[i % len(rank_pool)]
        a, b = machines[0], machines[-1]
        product = recipe["products"][0]
        target = [1,5,10,30][i % 4]
        left = math_example(profile, recipe, a, product, target)
        right = math_example(profile, recipe, b, product, target)
        watts_a = left["theoretical_active_power_watts"]
        watts_b = right["theoretical_active_power_watts"]
        # Only compare theoretical active power when power is reported for both.
        winner = None
        if watts_a is not None and watts_b is not None:
            winner = ("A" if watts_a < watts_b else
                      "B" if watts_b < watts_a else "tie")
        store.emit("optimization_preferences", {
            "task":"compare_machine_choices",
            "recipe":recipe["name"],
            "profile_id":profile["profile_id"], "game_version":profile["game_version"],
            "goal": {"product":product["name"], "rate_items_per_second":target},
            "candidate_A":{"machine":a["name"],"count":left["minimum_machine_count"],
                           "theoretical_power_watts":watts_a},
            "candidate_B":{"machine":b["name"],"count":right["minimum_machine_count"],
                           "theoretical_power_watts":watts_b},
            "metric":"theoretical_active_power_only",
            "lower_power_choice":winner,
            "physical_performance_verified":False,
            "cannot_infer":"quality_throughput_UPS_footprint_or_real_efficiency",
            "evidence_tier":"derived_from_observed_catalog"
        }, profile["profile_id"]+":"+recipe["name"])
    rng.shuffle(mod_pool)
    for i in range(TARGETS["space_age_modded"]):
        profile, recipe = mod_pool[i % len(mod_pool)]
        store.emit("space_age_modded",{
            "task":"inspect_recipe_in_active_mod_catalog",
            "profile_id":profile["profile_id"],
            "game_version":profile["game_version"],
            "source_fingerprint":profile["source_fingerprint"],
            "enabled_content":profile["mods"],
            "recipe":recipe,
            "question":"What observed recipe and mod rules apply before planning production?",
            "evidence_tier":"observed_catalog_snapshot",
            "does_not_prove":"surface_placement_or_technology_prerequisite"
        }, profile["profile_id"]+":"+recipe["name"])


def structural_tasks(store):
    with REFERENCE.open("r", encoding="utf-8") as stream:
        blueprints = [json.loads(line) for line in stream]
    rng = random.Random(44100)
    rng.shuffle(blueprints)
    good = [r for r in blueprints if r.get("status")=="extracted"
            and r.get("entities",0) > 0]
    for i in range(TARGETS["blueprint_problem_tasks"]):
        r = good[i % len(good)]
        recipes = sorted(r.get("recipes",{}))
        prototypes = sorted(r.get("prototypes",{}),key=lambda x:(-r["prototypes"][x],x))
        group = r.get("family_id","unknown")
        store.emit("blueprint_problem_tasks", {
            "task":"retrieve_related_blueprint_candidate",
            "query":{"label_hint":r["label"],
                     "recipes_seen":recipes[:5],
                     "dominant_entities":prototypes[:10],
                     "required_version_validation":True},
            "reference_blueprint_id":r["blueprint_id"],
            "source":r["source"],
            "source_family":group,
            "approximate_bounds":r.get("position_bounds"),
            "claimed_game_major":r.get("game_major"),
            "target_rate_items_per_second":None,
            "output_blueprint_is_verified_solution":False,
            "evidence_tier":"third_party_reference_only",
            "license_status":r["license_status"],
            "training_approved":False
        },group, split_override=r["split"].replace("_candidate", ""))
    # High-value category discovery: only label what is actually in the source.
    candidates = [r for r in good if any(
        term in " ".join(r.get("prototypes",{})).lower()
        for term in ("rail", "train", "station", "combinator", "roboport",
                     "signal", "belt", "loader", "inserter"))]
    for i in range(TARGETS["advanced_logistics"]):
        r = candidates[i % len(candidates)]
        names = list(r["prototypes"])
        names_lower = " ".join(names).lower()
        kind = [name for name,trigger in (
            ("trains","rail"),("circuit_network","combinator"),
            ("robot_logistics","roboport"),("belt_network","belt"),
            ("inserter_handling","inserter"))
            if trigger in names_lower]
        store.emit("advanced_logistics", {
            "task":"identify_logistics_components",
            "blueprint_id":r["blueprint_id"],
            "source":r["source"],
            "source_family":r["family_id"],
            "observed_entity_types":r["prototypes"],
            "circuit_connection_endpoints":r["circuit_link_endpoints"],
            "category_candidates":kind,
            "network_connectivity_verified":False,
            "evidence_tier":"third_party_reference_only",
            "training_approved":False
        },r["family_id"], split_override=r["split"].replace("_candidate", ""))
    # A benchmark plan, not a fabricated completed benchmark.
    eval_candidates = [r for r in good if r.get("game_major") == 2
                       and 10 <= r["entities"] <= 2000 and r.get("recipes")]
    for i in range(min(TARGETS["benchmark_queue"],len(eval_candidates))):
        r = eval_candidates[i]
        store.emit("benchmark_queue", {
            "task":"future_disposable_save_physical_validation",
            "blueprint_id":r["blueprint_id"],
            "source":r["source"],
            "game_major_claimed":r.get("game_major"),
            "tests":["prototype_availability","placement","electric_network",
                     "item_connections","fluid_connections","production",
                     "target_rate_if_supplied","UPS"],
            "target_rate":None,
            "status":"pending_not_run",
            "requires_disposable_test_save":True,
            "steam_save_modification_allowed":False,
            "evidence_tier":"untested_reference_candidate",
            "training_approved":False
        },r["family_id"], split_override=r["split"].replace("_candidate", ""))


def routing_and_trajectories(store):
    for i in range(TARGETS["routing_geometry"]):
        route = route_example(i)
        store.emit("routing_geometry",route,"route_family:"+str(i//5))
        if i < TARGETS["repair_cases"]:
            store.emit("repair_cases",fault_example(route,i),
                       "route_family:"+str(i//5))
        if i < TARGETS["autonomous_trajectories"]:
            store.emit("autonomous_trajectories",{
                "task":"simulated_observe_plan_act_verify",
                "environment":"abstract_grid_not_real_factorio",
                "observations":route["input"],
                "steps":[{"action":"observe_blocked_grid"},
                         {"action":"compute_shortest_safe_route",
                          "result":route["output"]["path"]},
                         {"action":"place_abstract_route_cells",
                          "result":"deterministic_simulation"},
                         {"action":"verify_obstacle_free",
                          "result":"passed_by_graph_solver"}],
                "game_tool_calls_executed":False,
                "evidence_tier":"original_synthetic_simulation",
                "physical_test_passed":False,
                "training_approved":False
            },"route_family:"+str(i//5))


def physical_evidence(store):
    paths = sorted(SMOKE.rglob("result.json"))
    for path in paths:
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError,OSError):
            continue
        test = obj.get("test")
        save_unchanged = obj.get("steam_session_modified") is False
        clean = not obj.get("errors")
        placed = obj.get("placement_complete") is True
        store.emit("physical_validation_evidence", {
            "task":"audit_historical_physical_test",
            "evidence_source":str(path.relative_to(ROOT)),
            "game_version":obj.get("game_version"),
            "scenario":test,
            "source_save":obj.get("source_save"),
            "reported_placement_complete":placed,
            "reported_no_errors":clean,
            "steam_session_unmodified":save_unchanged,
            "production_measured_in_this_record":False,
            "target_rate_verified":False,
            "evidence_tier":"historical_local_smoke_report",
            "expert_rated":False,
            "physical_test_passed":bool(save_unchanged and clean and placed),
            "training_approved":False
        },str(path.parent.relative_to(ROOT)))


def build(destination):
    if destination.exists():
        existing = list(destination.glob("*.jsonl"))
        if existing:
            raise RuntimeError("Refusing to overwrite an existing dataset: "+str(destination))
    store = Store(destination)
    try:
        observed = profiles()
        if not observed:
            raise RuntimeError("No usable observed game catalogs found")
        ranks, modded = mechanics_and_math(store, observed)
        make_preferences_and_modded(store, ranks, modded)
        structural_tasks(store)
        routing_and_trajectories(store)
        physical_evidence(store)
    finally:
        store.close()
    # Explicit separation of untested/derived/simulated and historical evidence.
    targets = dict(TARGETS)
    result = {
        "schema":"autoengineer-expert-training-datasets-v3",
        "profile_snapshots":[{"profile_id":p["profile_id"],
                              "game_version":p["game_version"],
                              "source":p["source_path"],
                              "recipe_count":len(p["recipes"]),
                              "machine_count":len(p["machines"]),
                              "source_fingerprint":p["source_fingerprint"]}
                             for p in observed],
        "counts":dict(store.counts),
        "splits":{k:dict(v) for k,v in store.splits.items()},
        "targets_for_synthetic_and_queue_sets":targets,
        "all_generated_outputs_training_approved":False,
        "silver_live_history_available":store.counts["physical_validation_evidence"],
        "new_physical_tests_executed":0,
        "new_verified_throughput_measurements":0,
        "examples_fine_tune_ready":0,
        "notes":[
            "Observed catalogs are snapshots, not proof that prototypes are currently active.",
            "Mathematical examples assume deterministic quantities and constant supplies.",
            "Routing, repairs, and agent trajectories are grid simulations, not Factorio builds.",
            "Blueprint retrieval and logistics cases are third-party reference candidates.",
            "Optimization comparisons rank theoretical active power only, never real UPS.",
            "Physical verification records summarize earlier local smoke reports.",
            "Benchmark queue contains pending tasks; it is not completed test evidence.",
            "Use a lineage/near-duplicate audit across sources before training."
        ]
    }
    (destination/"manifest.json").write_text(
        json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=OUT)
    args=parser.parse_args()
    result=build(args.output)
    print(json.dumps({"counts":result["counts"],
                      "profiles":len(result["profile_snapshots"]),
                      "new_live_tests":result["new_physical_tests_executed"],
                      "output":str(args.output)},indent=2))


if __name__ == "__main__":
    main()
