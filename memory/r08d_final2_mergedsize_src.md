"""Measure the merged observer frame size as the chunk cache grows.

This reproduces the dashboard's own publication path
(``DashboardFeed.publish`` -> ``remember`` -> ``merged_map``) from the live
read-only chunk observations, and reports the published line length against
the 1 MiB limit enforced by ``parse_frame``.

Nothing is written to the game. The chunks are read with the read-only
``autoengineer_view`` tool only.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(r"D:\AI\Factorio-AutoEngineer-Source")
sys.path.insert(0, str(ROOT / "agent"))

from dashboard_feed import PREFIX, DashboardFeed  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

PROFILE = ROOT / ".local" / "launcher-profiles" / "2.1.23"
CONFIG = PROFILE / "config.ini"
DLL = ROOT / ".local" / "live-pillow-2.1.23" / "backend-patched-2.1.23" / "FactorioMCP.dll"
OUT = ROOT / ".local" / "scratch" / "r08d_final2_merged_frame_sizes.json"
LIMIT = 1048576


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
    return json.loads(next(c.text for c in result.content if getattr(c, "type", "") == "text"))


async def main():
    host, port, password = read_socket()
    feed = DashboardFeed()
    rows = []
    async with stdio_client(backend_params(host, port, password)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            base = await read_view(session, 0, 0)
            player = base.get("position") or {}
            cx = int(float(player.get("x", 0.0)) // 64)
            cy = int(float(player.get("y", 0.0)) // 64)

            # The observer's own cycle: the base frame first, then the
            # viewport chunks in the order the observer requests them.
            sequence = [(cx, cy)]
            for dy in range(-3, 3):
                for dx in range(-2, 4):
                    if (dx, dy) != (0, 0):
                        sequence.append((cx + dx, cy + dy))

            for index, (qx, qy) in enumerate(sequence, start=1):
                frame = await read_view(session, qx, qy)
                try:
                    merged = feed.remember(frame)
                except Exception as exc:
                    print("  remember failed", type(exc).__name__, exc)
                    merged = feed.merged_map()
                data = dict(frame)
                data["map"] = merged
                published = len(PREFIX) + len(json.dumps(
                    {"schema": 1, "status": "ok", **data},
                    separators=(",", ":"), allow_nan=False,
                ))
                rows.append({
                    "step": index,
                    "chunk": [qx, qy],
                    "cached_chunks": len(feed.cache.records()),
                    "published_line_bytes": published,
                    "over_limit": published > LIMIT,
                    "headroom_bytes": LIMIT - published,
                })
                print("STEP %2d chunk=%s cached=%d published=%d over_limit=%s headroom=%d"
                      % (index, rows[-1]["chunk"], rows[-1]["cached_chunks"],
                         published, rows[-1]["over_limit"], rows[-1]["headroom_bytes"]))

    report = {
        "limit_bytes": LIMIT,
        "steps": len(rows),
        "final_cached_chunks": rows[-1]["cached_chunks"] if rows else 0,
        "final_published_line_bytes": rows[-1]["published_line_bytes"] if rows else 0,
        "first_over_limit_step": next(
            (r["step"] for r in rows if r["over_limit"]), None
        ),
        "first_over_limit_chunk": next(
            (r["chunk"] for r in rows if r["over_limit"]), None
        ),
        "steps_over_limit": [r["step"] for r in rows if r["over_limit"]],
        "rows": rows,
    }
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
