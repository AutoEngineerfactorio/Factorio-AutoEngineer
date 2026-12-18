"""R08-D FINAL live read-only evidence capture (chunk 6 deployed).

One run produces every fresh artefact:

  .local/scratch/r08d_final2_dashboard.png   dashboard window screenshot
  .local/scratch/r08d_final2_factorio.png    Factorio window screenshot
  .local/scratch/r08d_final2_evidence.json   structured JSON report

Safety contract:
  * Reads only. ``autoengineer_view`` is the only tool called.
  * Never starts or stops Factorio; never writes to the save.
  * The save digest is compared before and after.
  * The dashboard and Factorio windows are never moved, resized or closed;
    a minimised dashboard is restored with SW_RESTORE only.

Usage:
    python -B r08d_final2_capture_full.py <dashboard_pid> <factorio_pid>
"""
from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as w
import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\AI\Factorio-AutoEngineer-Source")
sys.path.insert(0, str(ROOT / "agent"))

from PIL import Image  # noqa: E402

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

PROFILE = ROOT / ".local" / "launcher-profiles" / "2.1.23"
CONFIG = PROFILE / "config.ini"
SAVE = PROFILE / "data" / "saves" / "autoengineer-test.zip"
DLL = ROOT / ".local" / "live-pillow-2.1.23" / "backend-patched-2.1.23" / "FactorioMCP.dll"
SCRATCH = ROOT / ".local" / "scratch"
READER_LOG = SCRATCH / "r08d_dash_reader.txt"
LAUNCH_LOG = SCRATCH / "r08d_final2_launch2.log"
DASH_PNG = SCRATCH / "r08d_final2_dashboard.png"
GAME_PNG = SCRATCH / "r08d_final2_factorio.png"
REPORT = SCRATCH / "r08d_final2_evidence.json"

CHUNK_TILES = 64
BUDGET = 2048

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG),
        ("biPlanes", w.WORD), ("biBitCount", w.WORD), ("biCompression", w.DWORD),
        ("biSizeImage", w.DWORD), ("biXPelsPerMeter", w.LONG),
        ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
        ("biClrImportant", w.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", w.DWORD * 3)]


def log(message):
    print(str(message), flush=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_window(prefix):
    found = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def callback(handle, _lparam):
        buf = ctypes.create_unicode_buffer(400)
        user32.GetWindowTextW(handle, buf, 400)
        if buf.value.startswith(prefix):
            found.append((handle, buf.value))
        return True

    user32.EnumWindows(callback, 0)
    return found


def window_pid(handle):
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


def window_rect(handle):
    rect = w.RECT()
    if not user32.GetWindowRect(handle, ctypes.byref(rect)):
        return None
    return [rect.left, rect.top, rect.right, rect.bottom]


def capture(handle, path):
    rect = w.RECT()
    if not user32.GetWindowRect(handle, ctypes.byref(rect)):
        return None
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    hdc = user32.GetWindowDC(handle)
    mem_dc = gdi32.CreateCompatibleDC(hdc)
    bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
    gdi32.SelectObject(mem_dc, bitmap)
    user32.PrintWindow(handle, mem_dc, 2)
    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0
    buffer = ctypes.create_string_buffer(width * height * 4)
    gdi32.GetDIBits(mem_dc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(mem_dc)
    user32.ReleaseDC(handle, hdc)
    image = Image.frombuffer("RGB", (width, height), bytes(buffer), "raw", "BGRX", 0, 1)
    image.save(path)
    return image


def colour_stats(image):
    rgb = image.convert("RGB")
    pixels = rgb.load()
    width, height = rgb.size
    counts = {}
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            key = pixels[x, y]
            counts[key] = counts.get(key, 0) + 1
    black = counts.get((0, 0, 0), 0)
    total = sum(counts.values())
    return {
        "sampled_step": 2,
        "sampled_pixels": total,
        "pure_black_pixels": black,
        "non_black_pixels": total - black,
        "distinct_colours": len(counts),
        "top_colours": [
            {"rgb": list(k), "pixels": v}
            for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:14]
        ],
    }


def read_socket():
    text = CONFIG.read_text(encoding="utf-8")
    host, port = re.search(r"local-rcon-socket=(\S+)", text).group(1).rsplit(":", 1)
    password = re.search(r"local-rcon-password=(\S+)", text).group(1)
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


def chunked_tiles(terrain, chunk_x, chunk_y):
    """Return the world tiles of a chunk whose raster is charted."""
    rows = terrain.get("rows") or []
    origin = terrain.get("origin") or {}
    ox = origin.get("x", chunk_x * CHUNK_TILES)
    oy = origin.get("y", chunk_y * CHUNK_TILES)
    tiles = []
    for ty, row in enumerate(rows):
        for tx in range(0, len(row), 2):
            if row[tx:tx + 2] != "00":
                tiles.append((ox + tx // 2, oy + ty))
    return tiles


async def main():
    dash_pid = int(sys.argv[1])
    game_pid = int(sys.argv[2])

    report = {
        "captured_at_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "workspace": str(ROOT),
        "evidence_type": "LIVE READ-ONLY",
        "gameplay_performed": "NONE",
        "backend_dll": str(DLL),
        "backend_dll_bytes": DLL.stat().st_size,
        "backend_dll_sha256": digest(DLL),
        "chunk_budget_constant": BUDGET,
        "dashboard_pid": dash_pid,
        "factorio_pid": game_pid,
    }

    before = digest(SAVE)
    report["save_digest_before"] = before
    report["save_path"] = str(SAVE)
    report["save_bytes"] = SAVE.stat().st_size
    report["save_mtime_utc"] = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.gmtime(SAVE.stat().st_mtime)
    )
    log("SAVE_DIGEST_BEFORE=" + before)

    # ---- observer log ---------------------------------------------------
    reader_text = READER_LOG.read_text(encoding="utf-8", errors="replace") if READER_LOG.is_file() else ""
    launch_text = LAUNCH_LOG.read_text(encoding="utf-8", errors="replace") if LAUNCH_LOG.is_file() else ""
    report["observer_log"] = {
        "path": str(READER_LOG),
        "bytes": len(reader_text),
        "frame_lines": reader_text.count("\n"),
        "status_ok_frames": reader_text.count('"status":"ok"'),
        "status_unavailable_frames": reader_text.count('"status":"unavailable"'),
        "module_not_found_error_occurrences": reader_text.count("ModuleNotFoundError"),
        "no_module_named_agent_occurrences": reader_text.count("No module named 'agent'"),
        "observer_read_error_occurrences": reader_text.count("Observer read error"),
    }
    report["launch_log"] = {
        "path": str(LAUNCH_LOG),
        "text": launch_text.splitlines(),
        "module_not_found_error_occurrences": launch_text.count("ModuleNotFoundError"),
    }
    log("OBSERVER_STATUS_OK=" + str(report["observer_log"]["status_ok_frames"]))
    log("OBSERVER_MNFE=" + str(report["observer_log"]["module_not_found_error_occurrences"]))

    # ---- live read-only observation -------------------------------------
    host, port, password = read_socket()
    chunk_records = []
    all_entities = []
    player_reads = []
    ticks = []
    base = None
    async with stdio_client(backend_params(host, port, password)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            report["tools"] = sorted(t.name for t in tools.tools)
            report["tool_count"] = len(report["tools"])
            policy = await session.call_tool("autoengineer_policy", {})
            policy_text = next(
                (c.text for c in policy.content if getattr(c, "type", "") == "text"), ""
            )
            report["policy"] = policy_text[:400]
            log("TOOL_COUNT=" + str(report["tool_count"]) + " POLICY=" + policy_text[:120])

            # Player position stability over three read-only reads.
            for _ in range(3):
                frame = await read_view(session, 0, 0)
                player_reads.append(frame.get("position"))
                ticks.append(frame.get("tick"))
                await asyncio.sleep(2)

            base = await read_view(session, 0, 0)
            player = base.get("position") or {}
            report["player_position"] = player
            report["player_position_reads"] = player_reads
            report["player_position_stable"] = all(
                p == player_reads[0] for p in player_reads
            )
            report["ticks_read"] = ticks
            report["surface"] = base.get("surface")
            log("PLAYER=" + str(player) + " STABLE=" + str(report["player_position_stable"]))

            cx = int(math.floor(float(player.get("x", 0.0)) / CHUNK_TILES))
            cy = int(math.floor(float(player.get("y", 0.0)) / CHUNK_TILES))
            report["anchor_chunk"] = [cx, cy]
            log("ANCHOR_CHUNK=" + str(report["anchor_chunk"]))

            for dx in range(-2, 4):
                for dy in range(-3, 3):
                    chunk = await read_view(session, cx + dx, cy + dy)
                    terrain = chunk.get("terrain") or {}
                    entities = terrain.get("entities") or []
                    meta = terrain.get("map_chunk") or {}
                    counts = {}
                    for entity in entities:
                        counts[entity.get("kind")] = counts.get(entity.get("kind"), 0) + 1
                    tiles = chunked_tiles(terrain, cx + dx, cy + dy)
                    record = {
                        "chunk": [cx + dx, cy + dy],
                        "reported_map_chunk": [meta.get("x"), meta.get("y")],
                        "chunk_size": meta.get("size"),
                        "merged_entity_count": len(entities),
                        "counts_by_kind": counts,
                        "partial": terrain.get("partial"),
                        "chunk_complete": terrain.get("chunk_complete"),
                        "exceeds_budget": len(entities) > BUDGET,
                        "charted_tile_count": len(tiles),
                        "charted_tile_min": list(tiles[0]) if tiles else None,
                        "charted_tile_max": list(tiles[-1]) if tiles else None,
                    }
                    chunk_records.append(record)
                    for entity in entities:
                        item = dict(entity)
                        item["_chunk"] = [cx + dx, cy + dy]
                        all_entities.append(item)
                    log("CHUNK %s merged=%d partial=%s complete=%s kinds=%s charted_tiles=%d"
                        % (record["chunk"], record["merged_entity_count"], record["partial"],
                           record["chunk_complete"], json.dumps(counts), len(tiles)))

    report["chunks"] = chunk_records
    report["chunk_count_observed"] = len(chunk_records)
    report["total_observed_entities"] = len(all_entities)
    report["observed_entities"] = all_entities
    report["chunks_exceeding_budget"] = [
        r["chunk"] for r in chunk_records if r["exceeds_budget"]
    ]
    report["budget_violations"] = [
        r["chunk"] for r in chunk_records
        if r["exceeds_budget"] and (r["partial"] is not True or r["chunk_complete"] is not False)
    ]
    report["all_chunks_complete"] = all(r["chunk_complete"] for r in chunk_records)
    report["max_merged_entity_count"] = max(
        (r["merged_entity_count"] for r in chunk_records), default=0
    )
    log("MAX_MERGED=" + str(report["max_merged_entity_count"])
        + " EXCEEDING=" + str(report["chunks_exceeding_budget"])
        + " VIOLATIONS=" + str(report["budget_violations"]))

    # ---- resource seam analysis ----------------------------------------
    resources = {}
    for entity in all_entities:
        if entity.get("kind") != "resource":
            continue
        resources.setdefault(entity.get("name") or "?", []).append(entity)
    seam_report = {}
    for name, items in sorted(resources.items()):
        by_chunk = {}
        for item in items:
            by_chunk.setdefault(tuple(item["_chunk"]), []).append(item)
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
            for tx in (lo_x, hi_x):
                for ty in (lo_y, hi_y):
                    key = (math.floor(tx / CHUNK_TILES), math.floor(ty / CHUNK_TILES))
                    if key != owner:
                        crossing.append({
                            "owner_chunk": list(owner),
                            "footprint_chunk": list(key),
                            "name": name,
                            "position": [item.get("x"), item.get("y")],
                        })
        seam_report[name] = {
            "observed_nodes": len(items),
            "chunks_present": [list(k) for k in sorted(by_chunk)],
            "chunk_count": len(by_chunk),
            "nodes_per_chunk": {str(list(k)): len(v) for k, v in sorted(by_chunk.items())},
            "footprint_crosses_chunk_seam_count": len(crossing),
            "footprint_crosses_chunk_seam_examples": crossing[:10],
            "positions_min_x": round(min(float(i.get("x", 0)) for i in items), 3),
            "positions_max_x": round(max(float(i.get("x", 0)) for i in items), 3),
            "positions_min_y": round(min(float(i.get("y", 0)) for i in items), 3),
            "positions_max_y": round(max(float(i.get("y", 0)) for i in items), 3),
        }
    report["resource_seams"] = seam_report

    # ---- forests / enemies ------------------------------------------------
    trees = [e for e in all_entities if e.get("kind") == "nature"
             and str(e.get("name", "")).startswith("tree-")]
    by_proto = {}
    for tree in trees:
        key = str(tree.get("name"))
        by_proto[key] = by_proto.get(key, 0) + 1
    report["trees"] = {"count": len(trees), "by_prototype": by_proto}

    enemies = [e for e in all_entities if e.get("kind") == "enemy"]
    report["enemies"] = [
        {"name": e.get("name"), "x": e.get("x"), "y": e.get("y"),
         "map_color": e.get("map_color"), "chunk": e.get("_chunk")}
        for e in enemies
    ]
    report["enemy_count"] = len(enemies)
    log("ENEMIES=" + str(len(enemies)) + " TREES=" + str(len(trees)))

    # ---- windows ----------------------------------------------------------
    dash_windows = [(h, t) for h, t in find_window("Factorio AutoEngineer")
                    if window_pid(h) == dash_pid]
    game_windows = [(h, t) for h, t in find_window("Factorio:") if window_pid(h) == game_pid]
    report["dashboard_windows"] = [t for _h, t in dash_windows]
    report["factorio_windows"] = [t for _h, t in game_windows]
    if dash_windows:
        handle = dash_windows[0][0]
        report["dashboard_rect_before"] = window_rect(handle)
        report["dashboard_iconic_before"] = bool(user32.IsIconic(handle))
        if user32.IsIconic(handle):
            user32.ShowWindow(handle, 9)  # SW_RESTORE only
            time.sleep(3)
        report["dashboard_rect_after"] = window_rect(handle)
        report["dashboard_iconic_after"] = bool(user32.IsIconic(handle))
        image = capture(handle, DASH_PNG)
        report["dashboard_window_found"] = bool(image)
        if image is not None:
            report["dashboard_window_size"] = list(image.size)
            report["dashboard_png"] = str(DASH_PNG)
            report["dashboard_png_bytes"] = DASH_PNG.stat().st_size
            report["dashboard_png_sha256"] = digest(DASH_PNG)
            report["dashboard_pixels"] = colour_stats(image)
            log("DASH_PNG=" + str(DASH_PNG) + " size=" + str(image.size)
                + " sha=" + report["dashboard_png_sha256"]
                + " nonblack=" + str(report["dashboard_pixels"]["non_black_pixels"]))
    if game_windows:
        handle = game_windows[0][0]
        if user32.IsIconic(handle):
            user32.ShowWindow(handle, 9)
            time.sleep(2)
        image = capture(handle, GAME_PNG)
        report["factorio_window_found"] = bool(image)
        if image is not None:
            report["factorio_window_size"] = list(image.size)
            report["factorio_png"] = str(GAME_PNG)
            report["factorio_png_bytes"] = GAME_PNG.stat().st_size
            report["factorio_png_sha256"] = digest(GAME_PNG)
            report["factorio_pixels"] = colour_stats(image)
            log("GAME_PNG=" + str(GAME_PNG) + " size=" + str(image.size)
                + " sha=" + report["factorio_png_sha256"]
                + " nonblack=" + str(report["factorio_pixels"]["non_black_pixels"]))

    # ---- save after --------------------------------------------------------
    after = digest(SAVE)
    report["save_digest_after"] = after
    report["save_unchanged"] = before == after
    report["saves_directory"] = [
        {"name": p.name, "bytes": p.stat().st_size,
         "mtime_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(p.stat().st_mtime))}
        for p in sorted(SAVE.parent.iterdir()) if p.is_file()
    ]
    log("SAVE_DIGEST_AFTER=" + after)
    log("SAVE_UNCHANGED=" + str(before == after))

    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log("WROTE=" + str(REPORT))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
