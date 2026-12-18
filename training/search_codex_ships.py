"""Search Codex ship and space-platform designs from the local classification index."""
import argparse
import json

from sync_factorio_codex import INDEX, SOURCE


def lookup(query, kind="all", limit=20):
    words=[token.casefold() for token in query.split()]
    records=[]
    path=SOURCE/"ships_and_platforms.jsonl"
    with path.open(encoding="utf-8") as source:
        for line in source:
            item=json.loads(line)
            if kind=="ships" and item["category"]!="spacecraft_with_thrusters":
                continue
            if kind=="platforms" and item["category"]=="spacecraft_with_thrusters":
                continue
            text=" ".join(str(item.get(k) or "") for k in
                          ("post_title","blueprint_label","category")).casefold()
            if all(x in text for x in words):
                item["indexed_blueprint_file_present"]=(
                    INDEX/(item["blueprint_id"]+".json")).exists()
                records.append(item)
    return sorted(
        records,
        key=lambda row:(not row["indexed_blueprint_file_present"],
                        -(row["classifier_evidence"]["thrusters"]),
                        row["post_id"])
    )[:limit]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms",nargs="*")
    parser.add_argument("--type",choices=("all","ships","platforms"),default="all")
    parser.add_argument("--limit",type=int,default=15)
    args=parser.parse_args()
    results=lookup(" ".join(args.terms),args.type,max(1,min(args.limit,50)))
    print(json.dumps({"results":results},ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
