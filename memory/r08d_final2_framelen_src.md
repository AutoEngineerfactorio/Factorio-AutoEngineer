"""Measure the observer frame sizes against the dashboard feed limit."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(r"D:\AI\Factorio-AutoEngineer-Source")
READER = ROOT / ".local" / "scratch" / "r08d_dash_reader.txt"
LIMIT = 1048576

text = READER.read_text(encoding="utf-8", errors="replace")
lines = text.splitlines()
lengths = []
for line in lines:
    match = re.search(r"LINE len=(\d+)", line)
    if match:
        lengths.append(int(match.group(1)))

lengths.sort()
report = {
    "reader_log": str(READER),
    "total_lines": len(lines),
    "frames_measured": len(lengths),
    "limit_bytes": LIMIT,
    "min": lengths[0] if lengths else None,
    "p50": lengths[len(lengths) // 2] if lengths else None,
    "p95": lengths[int(len(lengths) * 0.95)] if lengths else None,
    "max": lengths[-1] if lengths else None,
    "over_limit_count": sum(1 for x in lengths if x > LIMIT),
    "above_900k_count": sum(1 for x in lengths if x > 900000),
    "above_1m_count": sum(1 for x in lengths if x > 1048576),
}
print(json.dumps(report, indent=2))
out = ROOT / ".local" / "scratch" / "r08d_final2_frame_lengths.json"
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("WROTE", out)
