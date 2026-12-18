"""Preview three public Codex API designs and download shapes (no full strings logged)."""
import json,urllib.request,urllib.error,base64,zlib
from collections import Counter

def load(id):
    url=f"https://factoriocodex.com/api/v1/blueprints/{id}?skip_view=true"
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AutoEngineer-LocalIndex/0.1","Accept":"application/json"}),timeout=25) as r:
        raw=r.read(1_750_001)
    if len(raw)>1_750_000:
        print("SKIPPED_RESPONSE_TOO_BIG",id)
        return
    value=json.loads(raw)
    print("ID",id,"TITLE",value.get("title"),"ALLOW_FORKS",value.get("allow_forks"),"VERSION",value.get("game_version"),"CURRENT",value.get("current_version"),"NUM_VERSIONS",len(value.get("versions",[])),"BODY_SIZE",len(raw))
    for version in value.get("versions",[])[:2]:
        s=version.get("blueprint_string")
        print("REVISION",version.get("version_number"),"STRING_LEN",len(s) if isinstance(s,str) else None,"PREFIX",s[:1] if isinstance(s,str) else None,"KEYS",list(version))
        if isinstance(s,str) and s.startswith("0") and len(s)<1_000_000:
            bb=base64.b64decode(s[1:],validate=True)
            deco=zlib.decompressobj()
            data=deco.decompress(bb,8_000_000)
            if deco.eof and len(data)<8_000_000:
                x=json.loads(data)
                print("DECODED_ROOT",list(x),"BLUEPRINTS",len(x.get("blueprint_book",{}).get("blueprints",[])),"ENTITIES",len(x.get("blueprint",{}).get("entities",[])))

for id in (517,516,510,500,34):
    try:
        load(id)
    except Exception as exc:
        print("FAILED",id,type(exc).__name__,str(exc)[:140])
