"""Local, read-only browser for AutoEngineer's fast blueprint catalog."""
import base64
import hashlib
import html
import json
import re
import sqlite3
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

from fast_community_catalog import CATALOG, LIBRARY, search

HEX = re.compile(r"[0-9a-f]{64}\Z")


def count():
    with sqlite3.connect(f"{CATALOG.as_uri()}?mode=ro", uri=True) as db:
        return db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0]


def exchange_string(key):
    if not HEX.fullmatch(key):
        raise ValueError("invalid blueprint id")
    source = LIBRARY / (key + ".json")
    if source.stat().st_size > 128_000_000:
        raise ValueError("blueprint too large to encode")
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != key:
        raise ValueError("blueprint content hash mismatch")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or not isinstance(obj.get("entities", []), list):
        raise ValueError("not a blueprint")
    text = json.dumps({"blueprint": obj}, separators=(",", ":"), ensure_ascii=False)
    return "0" + base64.b64encode(zlib.compress(text.encode("utf-8"), level=6)).decode("ascii")


def page(query, offset):
    items = search(query, 50, CATALOG) if offset == 0 else []
    if offset:
        # FTS uses the same escaped query logic as the catalog search API.
        with sqlite3.connect(f"{CATALOG.as_uri()}?mode=ro", uri=True) as db:
            tokens = re.findall(r"\w+", query, re.UNICODE)
            if tokens:
                match = " AND ".join('"' + t.replace('"', '""') + '"*' for t in tokens)
                rows = db.execute("""
                    SELECT b.id,b.label,b.entity_count,b.source
                    FROM blueprint_fts f JOIN blueprints b ON b.pk=f.rowid
                    WHERE blueprint_fts MATCH ? ORDER BY bm25(blueprint_fts)
                    LIMIT 50 OFFSET ?
                """, (match, offset)).fetchall()
            else:
                rows = db.execute(
                    "SELECT id,label,entity_count,source FROM blueprints LIMIT 50 OFFSET ?",
                    (offset,)).fetchall()
        items = [dict(zip(("id", "label", "entity_count", "source"), row)) for row in rows]
    esc = html.escape
    lines = []
    for item in items:
        key = item["id"]
        lines.append("<tr><td>" + esc(item["label"] or "(unnamed)") +
                     "</td><td>" + str(item["entity_count"]) +
                     "</td><td><small>" + esc(item["source"]) +
                     "</small></td><td><a href='/download?id=" + key +
                     "'>Export string</a></td></tr>")
    q = quote(query)
    next_page = f"/?q={q}&offset={offset+50}"
    prev_page = f"/?q={q}&offset={max(0,offset-50)}"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoEngineer Blueprint Library</title>
<style>body{{font:16px system-ui;background:#171b20;color:#e7edf2;max-width:1150px;margin:32px auto;padding:0 16px}}
a{{color:#80c9ff}}input,button{{font:inherit;padding:10px;border-radius:6px}}input{{width:min(70%,550px)}}
table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:11px;border-bottom:1px solid #414a53}}
small{{color:#a8b4bf;overflow-wrap:anywhere}}.note{{color:#c6d0d8}}.scroll{{overflow-x:auto}}</style>
<h1>AutoEngineer Blueprint Library</h1>
<p><strong>{count():,}</strong> indexed blueprints. Search is immediate; blueprint contents load only when exported.</p>
<p class="note">Reference designs only. Licenses and compatibility not verified; not approved for model training.</p>
<form><input name="q" value="{esc(query,quote=True)}" placeholder="Try: science, rail, reactor, circuits"><button>Search</button></form>
<p>Showing {offset+1}–{offset+len(items)} of catalog results</p>
<div class="scroll"><table><tr><th>Blueprint</th><th>Entities</th><th>Source</th><th></th></tr>
{''.join(lines)}</table></div>
<p><a href="{prev_page}">Previous</a> · <a href="{next_page}">Next</a></p>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, content_type="text/html; charset=utf-8", filename=None, status=200):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        uri = urlsplit(self.path)
        args = parse_qs(uri.query)
        try:
            if uri.path == "/health":
                self.respond("ok", "text/plain")
            elif uri.path == "/download":
                key = args.get("id", [""])[0]
                self.respond(exchange_string(key), "text/plain; charset=utf-8",
                             filename=f"{key}.txt")
            elif uri.path == "/":
                query = args.get("q", [""])[0][:120]
                offset = max(0, min(80000, int(args.get("offset", ["0"])[0])))
                self.respond(page(query, offset))
            else:
                self.respond("Not found", "text/plain", status=404)
        except (OSError, ValueError, sqlite3.Error, json.JSONDecodeError) as exc:
            self.respond(f"Unavailable: {exc}", "text/plain", status=400)


if __name__ == "__main__":
    print("Blueprint library ready on http://127.0.0.1:5181", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 5181), Handler).serve_forever()
