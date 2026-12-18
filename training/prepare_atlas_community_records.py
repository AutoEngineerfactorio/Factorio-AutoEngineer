"""Prepare local Atlas community imports on 6 CPU processes; no database writes."""
import argparse
import base64
import hashlib
import json
import re
import subprocess
import zlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / ".local/factorio-training/atlas-cpu-stage"
SOURCE_ROOT = ROOT / ".local/factorio-training/community-sources"
OUTPUT = STAGE / "native-records"
SHA = re.compile(r"^[a-f0-9]{64}$")


def source_url(source, key, repos):
    source = source.replace("\\", "/")
    prefix = ".local/factorio-training/community-sources/"
    if source.startswith(prefix):
        relative = source[len(prefix):]
        repo, _, subpath = relative.partition("/")
        origin, revision = repos.get(repo, ("", ""))
        if origin.startswith("https://github.com/") and revision:
            path = "/".join(quote(p) for p in subpath.split("/"))
            return f"{origin.removesuffix('.git')}/blob/{revision}/{path}"
    if "factorio-prints-mirror" in source:
        return f"https://factorioprints.com/view/{Path(source).stem}"
    return f"http://127.0.0.1:5181/download?id={key}"


def prepare(row):
    key = row["id"]
    result = {"id": key, "original_source": row["source"],
              "training_allowed": False, "license_status": "review_required"}
    try:
        if not SHA.fullmatch(key):
            raise ValueError("invalid hash")
        original = Path(row["json_path"])
        raw = original.read_bytes()
        if len(raw) > 32_000_000 or hashlib.sha256(raw).hexdigest() != key:
            raise ValueError("oversize or content hash mismatch")
        bp = json.loads(raw)
        if not isinstance(bp, dict):
            raise ValueError("not a blueprint")
        entities = bp.get("entities")
        if not isinstance(entities, list) or not entities:
            raise ValueError("empty or invalid entities")
        existing = [e.get("entity_number") for e in entities]
        if all(number is None for number in existing):
            normalized = True
            for idx, entity in enumerate(entities, 1):
                entity["entity_number"] = idx
        else:
            normalized = False
            if len(set(existing)) != len(existing) or not all(
                type(number) is int and number > 0 for number in existing
            ):
                raise ValueError("mixed or duplicate entity numbers")
        # Preserve existing circuit connections; do not remap references blindly.
        number_set = {e["entity_number"] for e in entities}
        circuit_targets = set()
        for entity in entities:
            for circuit in entity.get("connections", {}).values():
                if not isinstance(circuit, dict):
                    continue
                for wires in circuit.values():
                    if isinstance(wires, list):
                        circuit_targets.update(w["entity_id"] for w in wires
                                               if isinstance(w, dict) and "entity_id" in w)
        if any(x not in number_set for x in circuit_targets):
            raise ValueError("circuit reference outside entities")
        bp.setdefault("item", "blueprint")
        payload = json.dumps({"blueprint": bp}, ensure_ascii=False, separators=(",", ":"))
        encoded = "0" + base64.b64encode(zlib.compress(payload.encode(), 6)).decode()
        if len(encoded) > 32_000_000:
            raise ValueError("exchange string too large")
        record = {
            "id": key, "blueprintString": encoded,
            "title": row.get("label") or "Untitled community blueprint",
            "source_url": row["origin_url"],
            "original_source": row["source"],
            "normalized_entity_numbers": normalized,
            "training_allowed": False,
            "license_status": "review_required",
        }
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / f"{key}.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        result.update(status="ready", normalized_entity_numbers=normalized,
                      blueprint_entities=len(entities))
    except (OSError, ValueError, TypeError, RecursionError, KeyError) as exc:
        result.update(status="review", reason=str(exc)[:200])
    return result


def repo_info():
    result = {}
    for folder in SOURCE_ROOT.iterdir():
        if not (folder / ".git").exists():
            continue
        try:
            origin = subprocess.check_output(["git", "-C", str(folder),
                "remote", "get-url", "origin"], text=True, stderr=subprocess.DEVNULL).strip()
            revision = subprocess.check_output(["git", "-C", str(folder),
                "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
            result[folder.name] = (origin, revision)
        except subprocess.CalledProcessError:
            continue
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.workers not in range(1, 13):
        parser.error("1-12 workers supported")
    repos = repo_info()
    with (STAGE / "manifest.jsonl").open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    for row in rows:
        row["origin_url"] = source_url(row["source"], row["id"], repos)
    counts = Counter()
    logs = STAGE / "native-preparation-manifest.jsonl"
    with ProcessPoolExecutor(max_workers=args.workers) as pool, logs.open("w", encoding="utf-8") as file:
        for entry in pool.map(prepare, rows, chunksize=3):
            file.write(json.dumps(entry) + "\n")
            counts[entry["status"]] += 1
            if entry["status"] == "ready" and entry["normalized_entity_numbers"]:
                counts["normalized_entity_numbers"] += 1
    print(json.dumps({"total": len(rows), **counts}, indent=2))


if __name__ == "__main__":
    main()
