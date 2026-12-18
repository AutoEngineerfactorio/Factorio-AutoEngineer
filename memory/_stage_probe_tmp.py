"""Temporary sandbox probe for sync_mod_stage removal semantics (deleted after use)."""
import pathlib
import shutil
import sys
import tempfile

sys.path.insert(0, "tests")
import sync_mod_stage as s  # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())
tgt = tmp / "staged"
tgt.mkdir()
# A stale staged file that no longer exists in the source tree.
(tgt / "obsolete.lua").write_text("old")
s.STAGE_TARGETS = (tgt,)
sys.argv = ["sync_mod_stage.py"]
rc = s.main()
out = ["RC=", str(rc), "remaining:", str(sorted(p.name for p in tgt.iterdir()))]
(tgt.parent / "probe_result.txt").write_text("\n".join(out), encoding="utf-8")
shutil.rmtree(tmp, ignore_errors=True)
