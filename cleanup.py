import json

FEED, PENDING = "data/feed.json", "data/pending.json"

feed = json.load(open(FEED, encoding="utf-8"))
keep = []
for e in feed:
    legacy = "keywords" not in e                       # old pipeline entries
    footer = "arxivlabs" in (e.get("summary") or "").lower()
    if not legacy and not footer:
        keep.append(e)
print(f"feed: {len(feed)} -> {len(keep)} (removed {len(feed) - len(keep)})")
json.dump(keep, open(FEED, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

pending = json.load(open(PENDING, encoding="utf-8"))
reset = 0
for r in pending:
    link = r.get("link") or ""
    stale = "arxiv.org" in link or "github.com" in link and any(
        p in link for p in ("/issues/", "/pull/", "/discussions/"))
    if stale and r.get("extraction_status") == "success":
        r.pop("extraction_status", None)
        r.pop("article_text", None)
        reset += 1
print(f"pending: reset extraction on {reset} of {len(pending)} records")
json.dump(pending, open(PENDING, "w", encoding="utf-8"), indent=2, ensure_ascii=False)