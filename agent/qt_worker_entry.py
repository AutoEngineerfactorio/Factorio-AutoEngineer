"""Tk-free console worker entry for packaged AutoEngineer."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--component", choices=[
        "dashboard", "dashboard_observer", "supervised_agent", "backend_check"])
    parser.add_argument("--profile")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    if args.component == "dashboard":
        from qt_desktop_entry import main as qt_main
        return qt_main()
    if args.component == "dashboard_observer":
        import dashboard_observer
        asyncio.run(dashboard_observer.main())
        return 0
    if args.component == "supervised_agent":
        import supervised_agent
        asyncio.run(supervised_agent.main())
        return 0
    if args.component == "backend_check":
        from autoengineer_config import mcp_parameters
        from dispatch_boundary import DispatchBoundary
        from mcp import ClientSession
        from mcp.client.stdio import stdio_client
        from mode_policy import ModePolicy

        async def check() -> None:
            async with stdio_client(mcp_parameters()) as (reader, writer):
                async with ClientSession(reader, writer) as raw:
                    await raw.initialize()
                    await DispatchBoundary(raw, policy=ModePolicy("helper")).verify()
        asyncio.run(check())
        print("POLICY_8_VERIFIED", flush=True)
        return 0
    if args.check:
        from launcher_services import Profile
        profile = Profile(args.profile)
        result = {"setup_valid": True, "profile": profile.identity,
                  "frozen": bool(getattr(sys, "frozen", False))}
        if args.report:
            Path(args.report).write_text(json.dumps(result))
        return 0
    parser.error("Worker requires --component or --check")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
