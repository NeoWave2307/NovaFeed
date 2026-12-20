import json, re
from ranking import make_id

FEED, SEEN = "data/feed.json", "data/seen.json"
leak = re.compile(r"\|.*\|.*|git clone|pip install|pipx install|docker compose|npm install")

feed = json.load(open(FEED, encoding="utf-8"))
seen = json.load(open(SEEN, encoding="utf-8"))

keep, removed = [], 0
for e in feed:
    if leak.search(e.get("summary") or ""):
        for s in e.get("sources", []):
            seen.pop(make_id(s.get("url", "")), None)
        removed += 1
        print("re-queued:", e["title"][:70])
    else:
        keep.append(e)

json.dump(keep, open(FEED, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
json.dump(seen, open(SEEN, "w", encoding="utf-8"), indent=2)
print(f"{removed} entr{'y' if removed == 1 else 'ies'} re-queued, {len(keep)} kept.")