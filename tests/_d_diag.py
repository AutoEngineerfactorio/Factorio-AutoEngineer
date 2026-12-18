"""One-off diagnostic: compare the mod source and staged observation_capabilities.lua."""
from __future__ import annotations

import difflib
import pathlib

SRC = pathlib.Path("factorio-mod/autoengineer-input_2.1.23/observation_capabilities.lua")
STG = pathlib.Path(".local/mod-test-mods/2.1.23/autoengineer-input_2.1.23/observation_capabilities.lua")

ra = SRC.read_bytes()
rb = STG.read_bytes()
a = ra.decode("utf-8").splitlines()
b = rb.decode("utf-8").splitlines()

lines = [
    f"src bytes {len(ra)} lines {len(a)}",
    f"stg bytes {len(rb)} lines {len(b)}",
    f"src crlf {ra.count(b'\r\n')} bare_lf {ra.count(b'\n')}",
    f"stg crlf {rb.count(b'\r\n')} bare_lf {rb.count(b'\n')}",
]
sm = difflib.SequenceMatcher(None, b, a, autojunk=False)
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag != "equal":
        lines.append(f"{tag} staged[{i1}:{i2}]={b[i1:i2]!r}")
        lines.append(f"        source[{j1}:{j2}]={a[j1:j2]!r}")
lines.append("src tail " + repr(ra[-80:]))
lines.append("stg tail " + repr(rb[-80:]))
n = min(len(ra), len(rb))
i = next((k for k in range(n) if ra[k] != rb[k]), n)
lines.append(f"first divergence byte {i}")
lines.append("src ctx " + repr(ra[max(0, i - 60):i + 60]))
lines.append("stg ctx " + repr(rb[max(0, i - 60):i + 60]))
pathlib.Path("tests/_d_diag.txt").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
