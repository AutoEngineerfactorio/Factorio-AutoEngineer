"""Conservative evidence-backed Factorio training corpus exporter."""
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".local/phase-d-physical-smoke"
DEST = ROOT / ".local/factorio-training/v1"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def build():
    rows = []
    for path in sorted(SOURCE.glob("*/result.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if record.get("errors") or record.get("steam_session_modified") is not False:
            continue
        tests = (
            ("generated_blueprint", "placement", lambda r:
             r.get("placement_complete") is True and r.get("failed") == {}
             and r.get("direct_created") == r.get("expected")),
            ("live_production", "gear_production", lambda r:
             r.get("production_observed") is True
             and r.get("observation", {}).get("output_gear_observed", 0) > 0),
            ("multi_material_crafting", "multi_output_production", lambda r:
             r.get("outputs_observed") is True and r.get("product_stored") is True
             and r.get("byproduct_stored") is True),
        )
        group = digest([record.get("source_save"), record.get("game_version"), record.get("test")])
        for key, task, predicate in tests:
            observed = record.get(key)
            if not isinstance(observed, dict) or not predicate(observed):
                continue
            row = {"task": task, "game_version": record.get("game_version"),
                   "input": {"observation": observed},
                   "output": {"outcome_verified": True, "scope": task,
                              "target_rate_verified": False},
                   "scenario_group": group,
                   "provenance": str(path.relative_to(ROOT)),
                   "tier": "silver", "expert_reviewed": False}
            row["id"] = digest(row)
            rows.append(row)
    rows = list({row["id"]: row for row in rows}.values())
    rows.sort(key=lambda row: row["id"])
    groups = sorted({row["scenario_group"] for row in rows})
    # Tiny samples are evaluation-only, never presented as training-ready.
    partition = {group: ("holdout" if len(groups) < 5 else
                          ("test" if i % 10 == 0 else
                           "validation" if i % 10 == 1 else "train"))
                 for i, group in enumerate(groups)}
    DEST.mkdir(parents=True, exist_ok=True)
    for part in ("train", "validation", "test", "holdout"):
        with (DEST / (part + ".jsonl")).open("w", encoding="utf-8") as out:
            for row in rows:
                if partition[row["scenario_group"]] == part:
                    out.write(json.dumps(row, sort_keys=True) + "\n")
    manifest = {"examples": len(rows), "scenario_groups": len(groups),
                "splits": dict(Counter(partition[row["scenario_group"]] for row in rows)),
                "gold_expert_examples": 0, "ready_to_finetune": False,
                "note": "Observed smoke-test successes, not expert blueprint demonstrations; no target-rate claims."}
    (DEST / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
