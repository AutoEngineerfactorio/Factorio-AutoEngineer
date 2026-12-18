"""Measure the live per-chunk observer frame sizes against the 1 MiB feed limit."""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(r"D:\AI\Factorio-AutoEngineer-Source")
sys.path.insert(0, str(ROOT / "agent"))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

PROFILE = ROOT / ".local" / "launcher-profiles" / "2.1.23"
CONFIG = PROFILE / "config.ini"
DLL = ROOT / ".local" / "live-pillow-2.1.23" / "backend-patched-2.1.23" / "FactorioMCP.dll"
OUT = ROOT / ".local" / "scratch" / "r08d_final2_live_frame_sizes.json"
PREFIX = "@AUTOENGINEER_VIEW "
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
    return next(c.text for c in result.content if getattr(c, "type", "") == "text")


async def main():
    host, port, password = read_socket()
    rows = []
    async with stdio_client(backend_params(host, port, password)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            base = await read_view(session, 0, 0)
            data = json.loads(base)
            player = data.get("position") or {}
            cx = int(float(player.get("x", 0.0)) // 64)
            cy = int(float(player.get("y", 0.0)) // 64)
            rows.append({"chunk": "base(no chunk args)", "payload_bytes": len(base),
                         "published_line_bytes": len(PREFIX) + len(base),
                         "over_limit": len(PREFIX) + len(base) > LIMIT})
            for dx in range(-2, 4):
                for dy in range(-3, 3):
                    text = await read_view(session, cx + dx, cy + dy)
                    published = len(PREFIX) + len(text)
                    rows.append({
                        "chunk": [cx + dx, cy + dy],
                        "payload_bytes": len(text),
                        "published_line_bytes": published,
                        "over_limit": published > LIMIT,
                    })
    rows.sort(key=lambda r: -r["published_line_bytes"])
    report = {
        "limit_bytes": LIMIT,
        "prefix_bytes": len(PREFIX),
        "max_published_line_bytes": rows[0]["published_line_bytes"] if rows else None,
        "over_limit_count": sum(1 for r in rows if r["over_limit"]),
        "rows": rows,
    }
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))
    for r in rows[:8]:
        print("  ", r)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
