"""Check whether the Factorio 2.1.23 Lua environment documents os.time()."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
out = []
archive = ROOT / ".local" / "factorio-api-offline" / "2.1.23" / "files"
for path in sorted(archive.glob("*.json")):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        continue
    blob = json.dumps(data)
    for needle in ("os.time", "LuaOs", "deterministic"):
        if needle in blob:
            out.append("%s mentions %s" % (path.name, needle))

# The documentation pages may carry the Lua environment notes.
for path in sorted(archive.rglob("*.html")):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    if "os.time" in text:
        out.append("%s mentions os.time" % path.name)

out.append("archive files: %s" % sorted(p.name for p in archive.iterdir())[:20])

Path(__file__).with_name("_probe_c_os.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")
