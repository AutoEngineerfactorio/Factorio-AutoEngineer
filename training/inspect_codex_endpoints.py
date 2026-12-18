"""Inspect public Codex sitemap and web assets for documented export links."""
import re
import urllib.request
from collections import Counter
from urllib.parse import urljoin

USER_AGENT="AutoEngineer-Local-Blueprint-Index/0.1 (human-requested, bounded)"
urls=[
    "https://factoriocodex.com/sitemap-blueprints.xml",
    "https://factoriocodex.com/assets/index-ClODq2oY.js",
    "https://factoriocodex.com/blueprints/34"
]
for url in urls:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":USER_AGENT,"Accept":"*/*"})
        with urllib.request.urlopen(req,timeout=30) as result:
            sample=result.read(3_500_001)
            text=sample.decode("utf-8","replace")
            print("URL",url,"STATUS",result.status,"TYPE",result.headers.get("content-type"),"BODY_LENGTH",len(sample),"OVERLIMIT",len(sample)>3_500_000)
            if url.endswith(".xml"):
                found=re.findall(r"<loc>([^<]+)</loc>",text)
                print("SITEMAP_URL_COUNT_IN_SAMPLE",len(found),"SAMPLE",found[:12],"LAST",found[-3:])
            elif url.endswith(".js"):
                for pat in [r"/api/[a-zA-Z0-9_/?=&.{}${}:-]+",
                            r"/blueprints/[a-zA-Z0-9_/?=&.{}${}:-]+",
                            r"View JSON",r"Get Blueprint",
                            r"blueprint_string",r"blueprintString",
                            r"downloadBlueprint",
                            r"fetchBlueprint"]:
                    matches=re.findall(pat,text,flags=re.I)
                    print("JS_PATTERN",pat,"COUNT",len(matches),"SAMPLE",list(dict.fromkeys(matches))[:25])
                print("API_CONTEXT")
                for match in list(re.finditer(r"/api/blueprints",text))[:8]:
                    print(text[max(0,match.start()-150):match.start()+300].replace("\n"," ")[:450])
            else:
                print("HEAD",text[:700])
    except Exception as exc:
        print("ERROR",url,type(exc).__name__,str(exc)[:280])
