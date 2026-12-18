"""Inspect formatting of a few public Codex exchange strings without printing their content."""
import base64
import json
import re
import urllib.request
from collections import Counter

IDS=[191,48,482,401,76,75,509,326]
for ident in IDS:
    url=f"https://factoriocodex.com/api/v1/blueprints/{ident}?skip_view=true"
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"AutoEngineer-LocalIndex/0.1"})
        with urllib.request.urlopen(req,timeout=22) as response:
            raw=response.read(12_000_001)
        obj=json.loads(raw)
        for v in obj.get("versions") or []:
            if v.get("version_number") != obj.get("current_version"):
                continue
            s=v.get("blueprint_string")
            if not isinstance(s,str):
                print("ID",ident,"TYPE",type(s).__name__)
                continue
            untrusted=set(s[1:])-set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=")
            valid_prefix=[s.startswith("0"),s[:1].isnumeric()]
            locations=[(m.start(),s[max(m.start()-4,0):m.start()+4].encode("ascii","backslashreplace").decode())
                       for m in list(re.finditer(r"[^A-Za-z0-9+/=]",s[1:]))[:5]]
            print("ID",ident,"LEN",len(s),"PREF",valid_prefix,
                  "FIRST",repr(s[:20]),"LAST",repr(s[-22:]),
                  "WRONG_CHARS",len(untrusted),"SAMPLES",locations,
                  "LINE_BREAKS",s.count("\n"),"SPACES",s.count(" "),
                  "ENCODING_CLASS",dict(Counter(s[1:]).most_common(3)))
    except Exception as exc:
        print("FAIL",ident,type(exc).__name__,str(exc)[:110])
