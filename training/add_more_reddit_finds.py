"""Import a small, attributed set of Reddit-linked FactorioBin posts."""
import html
import re
import urllib.request

import import_reddit_finds as importer

POSTS = [
    ("wqihda", "Gleba all-in-one science",
     "https://www.reddit.com/r/factorio/comments/1w7ba1j/"),
    ("z39dcf", "2.1 megabase blue science",
     "https://www.reddit.com/r/factorio/comments/1wddstc/"),
    ("hwmwvk", "2.1 asteroid-resistant space station",
     "https://www.reddit.com/r/factorio/comments/1xgz296/"),
    ("fhxefb", "Gleba factory with circuits",
     "https://www.reddit.com/r/factorio/comments/1xdqjtf/"),
    ("e3p8yu", "Space Age spaceship",
     "https://www.reddit.com/r/factorio/comments/1xg7rd6/"),
    ("q19d0i", "Space Age shattered planet ship",
     "https://www.reddit.com/r/factorio/comments/1xgazdi/"),
    ("gduqq0", "Gleba 40MW power",
     "https://www.reddit.com/r/factorio/comments/1lay0dd/"),
    ("7383w2", "Gleba factory",
     "https://www.reddit.com/r/factorio/comments/1v6kf7l/"),
]
results = []
for identifier, label, reddit in POSTS:
    post = "https://factoriobin.com/post/" + identifier
    try:
        req = urllib.request.Request(post, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as response:
            page = html.unescape(response.read(1_000_001).decode("utf-8"))
        match = re.search(r'href="(https://cdn\.factoriobin\.com/perma/bp/[^"]+\.txt)"', page)
        if not match:
            print("missing direct export link:", post, flush=True)
            continue
        results.append((identifier, label, reddit, post, match.group(1)))
    except (OSError, UnicodeError) as exc:
        print("skipped:", post, str(exc)[:150], flush=True)
print("direct exports verified", len(results), "of", len(POSTS), flush=True)
if results:
    importer.ITEMS = results
    importer.main()
