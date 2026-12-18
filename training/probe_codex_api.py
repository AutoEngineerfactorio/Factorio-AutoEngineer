"""Read-only three-request Codex public API preview. No blueprint bodies printed."""
import json,urllib.request,urllib.error
urls=[
 "https://factoriocodex.com/api/v1/blueprints?page=1&per_page=3",
 "https://factoriocodex.com/api/v1/blueprints/517?skip_view=true",
 "https://factoriocodex.com/api/v1/blueprints/34?skip_view=true",
]
for url in urls:
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AutoEngineer-Local-Blueprint-Index/0.1","Accept":"application/json"}),timeout=22) as r:
            raw=r.read(2_500_001)
            print("URL",url,"STATUS",r.status,"SIZE",len(raw),"MORE_THAN_LIMIT",len(raw)>2_500_000)
            obj=json.loads(raw)
            if isinstance(obj,dict):
                print("KEYS",list(obj.keys()))
                for key,v in obj.items():
                    if isinstance(v,list):
                        print("LIST",key,"LEN",len(v),"FIRST_KEYS",list(v[0])[:25] if v and isinstance(v[0],dict) else None)
                    elif isinstance(v,dict):
                        print("DICT",key,"KEYS",list(v)[:25])
                    elif isinstance(v,str):
                        print("STR",key,"LEN",len(v),"HEAD",v[:50] if len(v)<200 else "(omitted)")
                    else:
                        print("FIELD",key,type(v).__name__,str(v)[:120])
            else:
                print("BODY",type(obj).__name__)
    except Exception as exc:
        print("ERROR",url,type(exc).__name__,str(exc)[:180])
