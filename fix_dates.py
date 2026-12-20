import json
from ranking import parse_date, rank_score

FEED = "data/feed.json"
feed = json.load(open(FEED, encoding="utf-8"))

fixed = 0
for e in feed:
    if any(s.get("name") == "GitHub Trending" for s in e.get("sources", [])):
        # updated_at is when NovaFeed processed it, a fair stand-in for "trending date"
        e["published_at"] = e.get("updated_at") or e.get("published_at")
        fixed += 1

for e in feed:
    dt = parse_date(e.get("published_at"))
    e["rank_score"] = rank_score(e.get("relevance_score", 0), e.get("impact_score", 0), dt)
    e["signal_score"] = max(1, min(10, round(e["rank_score"] / 10)))

feed.sort(key=lambda e: e["rank_score"], reverse=True)
json.dump(feed, open(FEED, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"Fixed dates on {fixed} GitHub entries, re-ranked {len(feed)} entries.")