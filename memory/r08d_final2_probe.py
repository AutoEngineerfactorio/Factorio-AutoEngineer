"""R08-D final live read-only probe (chunk-6 evidence).

Performs ONLY read-only ``autoengineer_view`` calls against the deployed
patched backend and writes a structured JSON report. No gameplay action, no
RCON write, no charting, no save change.

Outputs:
  .local/scratch/r08d_final2_probe.json
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\AI\Factorio-AutoEngineer-Source")
sys.path.insert(0, str(ROOT / "agent"))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

PROFILE = ROOT / ".local" / "launcher-profiles" / "2.1.23"
CONFIG = PROFILE / "config.ini"
SAVE = PROFILE / "data" / "saves" / "autoengineer-test.zip"
DLL = ROOT / ".local" / "live-pillow-2.1.23" / "backend-patched-2.1.23" / "FactorioMCP.dll"
SCRATCH = ROOT / ".local" / "scratch"
REPORT = SCRATCH / "r08d_final2_probe.json"

CHUNK_TILES = 64
BUDGET = 2048


def log(message):
    print(str(message), flush=True)


def read_socket():
    text = CONFIG.read_text(encoding="utf-8")
    socket_match = re.search(r"local-rcon-socket=(\S+)", text)
    if socket_match is None:
        raise ValueError("local-rcon-socket not found in config")
    socket_value = socket_match.group(1)
    parts = socket_value.rsplit(":", 1)
    if len(parts) != 2:
        raise ValueError(f"local-rcon-socket is malformed: {socket_value!r}")
    host, port = parts
    password_match = re.search(r"local-rcon-password=(\S+)", text)
    if password_match is None:
        raise ValueError("local-rcon-password not found in config")
    password = password_match.group(1)
    return host, int(port), password


def backend_params(host, port, password):
    keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "TEMP", "TMP", "DOTNET_ROOT"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update({
        "FACTORIO_RCON_HOST": host,
        "FACTORIO_RCON_PORT": str(port),
        "FACTORIO_RCON_PASSWORD": password,
        "AUTOENGINEER_BACKEND_MODE": "helper",
        "Logging__LogLevel__Default": "None",
        "Logging__LogLevel__Microsoft": "None",
    })
    runtime = ROOT / ".local" / "live-pillow-2.1.23" / "backend-runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    return StdioServerParameters(command="dotnet", args=[str(DLL)], env=env, cwd=str(runtime))


async def read_view(session, chunk_x, chunk_y):
    result = await session.call_tool(
        "autoengineer_view", {"mapChunkX": chunk_x, "mapChunkY": chunk_y}
    )
    text = next(c.text for c in result.content if getattr(c, "type", "") == "text")
    return json.loads(text)


def chunk_entity_counts(entities):
    """Count observed entities per kind for one chunk."""
    counts = {}
    for entity in entities:
        kind = entity.get("kind")
        counts[kind] = counts.get(kind, 0) + 1
    return counts


def resource_name(entity):
    return entity.get("name") or "?"


async def main():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    host, port, password = read_socket()
    report = {
        "captured_at_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "workspace": str(ROOT),
        "evidence_type": "LIVE READ-ONLY",
        "gameplay_performed": "NONE",
        "backend_dll": str(DLL),
        "backend_dll_bytes": DLL.stat().st_size,
        "chunk_budget_constant": BUDGET,
    }

    chunk_records = []
    all_entities = []
    base = None
    player_positions = []
    ticks = []

    async with stdio_client(backend_params(host, port, password)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Player position stability: three read-only reads 2 s apart.
            for _ in range(3):
                frame = await read_view(session, 0, 0)
                player_positions.append(frame.get("position"))
                ticks.append(frame.get("tick"))
                await asyncio.sleep(2)

            base = await read_view(session, 0, 0)
            meta = (base.get("terrain") or {}).get("map_chunk") or {}
            cx = int(meta.get("x", 0))
            cy = int(meta.get("y", 0))
            report["base_chunk"] = meta
            report["surface"] = base.get("surface")
            report["player_position"] = base.get("position")
            report["player_position_reads"] = player_positions
            report["player_position_stable"] = all(p == player_positions[0] for p in player_positions)
            report["ticks_read"] = ticks
            log("PLAYER=" + str(base.get("position")) + " STABLE=" + str(report["player_position_stable"]))

            # Sweep a wide chunk window around the player, read-only.
            for dx in range(-2, 4):
                for dy in range(-3, 3):
                    frame = await read_view(session, cx + dx, cy + dy)
                    terrain = frame.get("terrain") or {}
                    entities = terrain.get("entities") or []
                    chunk_meta = terrain.get("map_chunk") or {}
                    counts = chunk_entity_counts(entities)
                    merged = len(entities)
                    record = {
                        "chunk": [cx + dx, cy + dy],
                        "reported_map_chunk": [chunk_meta.get("x"), chunk_meta.get("y")],
                        "chunk_size": chunk_meta.get("size"),
                        "merged_entity_count": merged,
                        "counts_by_kind": counts,
                        "partial": terrain.get("partial"),
                        "chunk_complete": terrain.get("chunk_complete"),
                        "exceeds_budget": merged > BUDGET,
                    }
                    chunk_records.append(record)
                    for entity in entities:
                        item = dict(entity)
                        item["_chunk"] = [cx + dx, cy + dy]
                        all_entities.append(item)
                    log(
                        "CHUNK %s merged=%d partial=%s chunk_complete=%s kinds=%s"
                        % (record["chunk"], merged, record["partial"],
                           record["chunk_complete"], json.dumps(counts))
                    )

    report["chunks"] = chunk_records
    report["chunk_count_observed"] = len(chunk_records)
    report["total_observed_entities"] = len(all_entities)
    report["chunks_exceeding_budget"] = [r["chunk"] for r in chunk_records if r["exceeds_budget"]]
    report["chunks_partial"] = [
        {"chunk": r["chunk"], "partial": r["partial"], "chunk_complete": r["chunk_complete"],
         "merged": r["merged_entity_count"]}
        for r in chunk_records if r["partial"] or not r["chunk_complete"]
    ]
    report["all_chunks_complete"] = all(r["chunk_complete"] for r in chunk_records)
    report["budget_violations"] = [
        r["chunk"] for r in chunk_records
        if r["exceeds_budget"] and (r["partial"] is not True or r["chunk_complete"] is not False)
    ]
    report["observed_entities"] = all_entities

    # ---- resource seam analysis ----------------------------------------
    # Group observed resource nodes by resource name and detect whether a
    # single observed deposit spans more than one 64-tile chunk.
    resources = {}
    for entity in all_entities:
        if entity.get("kind") != "resource":
            continue
        name = resource_name(entity)
        resources.setdefault(name, []).append(entity)

    seam_report = {}
    for name, items in sorted(resources.items()):
        by_chunk = {}
        for item in items:
            by_chunk.setdefault(tuple(item["_chunk"]), []).append(item)
        chunk_keys = sorted(by_chunk)
        # A node whose POSITION lies in one chunk but whose observed bounding
        # box reaches into a different chunk crosses a seam.
        crossing = []
        for item in items:
            bounds = item.get("bounds")
            if not bounds:
                continue
            owner = tuple(item["_chunk"])
            lo_x = bounds["left_top"]["x"]
            lo_y = bounds["left_top"]["y"]
            hi_x = bounds["right_bottom"]["x"]
            hi_y = bounds["right_bottom"]["y"]
            for tile_x in (lo_x, hi_x):
                for tile_y in (lo_y, hi_y):
                    key = (math.floor(tile_x / CHUNK_TILES), math.floor(tile_y / CHUNK_TILES))
                    if key != owner:
                        crossing.append({
                            "owner_chunk": list(owner),
                            "footprint_chunk": list(key),
                            "name": name,
                        })
        seam_report[name] = {
            "observed_nodes": len(items),
            "chunks_present": [list(k) for k in chunk_keys],
            "chunk_count": len(chunk_keys),
            "footprint_crosses_chunk_seam_count": len(crossing),
            "footprint_crosses_chunk_seam_examples": crossing[:8],
            "positions_min_x": round(min(float(i.get("x", 0)) for i in items), 3),
            "positions_max_x": round(max(float(i.get("x", 0)) for i in items), 3),
            "positions_min_y": round(min(float(i.get("y", 0)) for i in items), 3),
            "positions_max_y": round(max(float(i.get("y", 0)) for i in items), 3),
        }
    report["resource_seams"] = seam_report

    # ---- forests --------------------------------------------------------
    trees = [e for e in all_entities if e.get("kind") == "nature"
             and str(e.get("name", "")).startswith("tree-")]
    by_proto = {}
    for tree in trees:
        key = str(tree.get("name"))
        by_proto[key] = by_proto.get(key, 0) + 1
    report["trees"] = {"count": len(trees), "by_prototype": by_proto}

    # ---- enemies --------------------------------------------------------
    enemies = [e for e in all_entities if e.get("kind") == "enemy"]
    report["enemies"] = [
        {"name": e.get("name"), "x": e.get("x"), "y": e.get("y"),
         "map_color": e.get("map_color"), "chunk": e.get("_chunk")}
        for e in enemies
    ]
    report["enemy_count"] = len(enemies)

    # ---- save digest ----------------------------------------------------
    import hashlib
    report["save_digest_after"] = hashlib.sha256(SAVE.read_bytes()).hexdigest()
    report["save_path"] = str(SAVE)
    report["save_bytes"] = SAVE.stat().st_size
    report["saves_directory"] = [
        {"name": p.name, "bytes": p.stat().st_size,
         "mtime_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(p.stat().st_mtime))}
        for p in sorted(SAVE.parent.iterdir()) if p.is_file()
    ]

    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log("WROTE=" + str(REPORT))
    log("CHUNKS=" + str(len(chunk_records)) + " ENTITIES=" + str(len(all_entities)))
    log("BUDGET_VIOLATIONS=" + str(report["budget_violations"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
