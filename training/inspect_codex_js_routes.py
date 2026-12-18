"""Show only relevant public frontend API route definitions, not full JS."""
import re,urllib.request
url="https://factoriocodex.com/assets/index-ClODq2oY.js"
req=urllib.request.Request(url,headers={"User-Agent":"AutoEngineer-Local-Blueprint-Index/0.1"})
text=urllib.request.urlopen(req,timeout=20).read(3_100_000).decode("utf-8","replace")
terms=["/api/v1","/blueprints/${e}/details","/blueprints/${e}","/blueprints/${e}/details/${t}/string","blueprint_string","View JSON","Get Blueprint","API_BASE_URL","VITE_API","fetch("]
for term in terms:
    print("\n=== TERM",term,"HITS",text.count(term))
    for match in list(re.finditer(re.escape(term),text))[:4]:
        s=max(0,match.start()-280)
        e=min(len(text),match.end()+390)
        print(text[s:e].replace("\n"," ")[:740])
