"""Read-only Factorio Codex integration discovery; no bulk harvesting."""
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

urls=[
 "https://factoriocodex.com/robots.txt",
 "https://factoriocodex.com/sitemap.xml",
 "https://factoriocodex.com/",
 "https://factoriocodex.com/blueprints",
 "https://factoriocodex.com/blueprints/34",
 "https://factoriocodex.com/terms",
 "https://factoriocodex.com/privacy",
]
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"AutoEngineer-LocalIndex/0.1 (low-volume preview; no bulk crawling)","Accept":"text/html,application/xml,text/plain"})
    with urllib.request.urlopen(req,timeout=14) as resp:
        raw=resp.read(250000)
        return resp.status,resp.headers.get("Content-Type",""),raw.decode("utf-8",errors="replace"),resp.geturl()
for url in urls:
    try:
        status,content_type,text,redirect=get(url)
        title=re.search(r"<title[^>]*>(.*?)</title",text,re.I|re.S)
        print("URL",url,"STATUS",status,"TYPE",content_type,"LEN",len(text),"REDIRECT",redirect,"TITLE",title.group(1).strip()[:90] if title else "")
        if "robots.txt" in url or "sitemap.xml" in url:
            print("TEXT",text[:2600])
        elif "blueprints/34" in url:
            for token in ("__NEXT_DATA__","_next/static","Get Blueprint","View JSON","api/","canonical"):
                print("PAGE_TOKEN",token,text.find(token))
            print("SCRIPTS",re.findall(r'<script[^>]+src="([^"]+)"',text)[:12])
            print("LINKS",re.findall(r'href="([^"]+)"',text)[:14])
        elif url.endswith("/blueprints"):
            print("SCRIPTS",re.findall(r'<script[^>]+src="([^"]+)"',text)[:12])
            print("HREFS",re.findall(r'href="([^"]+)"',text)[:20])
    except (urllib.error.HTTPError,urllib.error.URLError,TimeoutError,OSError) as exc:
        print("URL",url,"ERROR",type(exc).__name__,str(exc)[:180])
