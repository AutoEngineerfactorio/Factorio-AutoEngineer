"""Bounded loopback health probe for the local llama.cpp service."""
from __future__ import annotations

import json
import urllib.request


def healthy_local_ai() -> bool:
    """Check the already-running localhost model; never start or stop it."""
    try:
        with urllib.request.urlopen(
                "http://127.0.0.1:8080/health", timeout=2) as reply:
            return (reply.status == 200
                    and json.load(reply).get("status") == "ok")
    except (OSError, ValueError, TypeError):
        return False
