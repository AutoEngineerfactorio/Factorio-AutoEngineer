"""Search the cached Factorio Codex public discovery catalog without network I/O."""
import argparse
import json

from sync_factorio_codex import SOURCE, ranking


def search(query, limit=12):
    tokens=[t.casefold() for t in query.split() if t.strip()]
    with (SOURCE/"discovered.jsonl").open(encoding="utf-8") as stream:
        rows=[json.loads(line) for line in stream]
    matches=[]
    for row in rows:
        tags=" ".join(str(x.get("name") or "") for x in (row.get("tags") or [])
                      if isinstance(x,dict))
        haystack=" ".join(str(row.get(key) or "") for key in
                          ("title","description","game_version"))+" "+tags
        haystack=haystack.casefold()
        if all(token in haystack for token in tokens):
            row["source_url"]=f"https://factoriocodex.com/blueprints/{row['id']}"
            row["imported_to_library"]=(SOURCE/f"linked-{row['id']}.json").exists()
            matches.append(row)
    matches.sort(key=lambda item:(-ranking(item),-item["id"]))
    return [
        {"title":x["title"],"id":x["id"],"version":x.get("game_version"),
         "source_url":x["source_url"],"imported_to_library":x["imported_to_library"]}
        for x in matches[:limit]
    ]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words",nargs="*")
    parser.add_argument("--limit",type=int,default=12)
    args=parser.parse_args()
    print(json.dumps({"query":" ".join(args.words),
                      "results":search(" ".join(args.words),max(1,min(50,args.limit)))},
                     indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
