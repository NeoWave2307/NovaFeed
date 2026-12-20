import json, textwrap

feed = json.load(open("data/feed.json", encoding="utf-8"))
out = []

for i, e in enumerate(feed, 1):
    out += [
        "=" * 78,
        f"#{i}  {e.get('title')}",
        f"URL:        {e.get('url')}",
        f"Site:       {e.get('site')}   |   Author: {e.get('author')}",
        f"Published:  {e.get('published_at')}   |   Type: {e.get('content_type')}"
        f"   |   Words: {e.get('word_count')}   |   Text from: {e.get('text_source')}",
        f"Category:   {e.get('category')}   |   Relevance: {e.get('relevance_score')}"
        f"   |   Impact: {e.get('impact_score')}   |   Rank: {e.get('rank_score')}",
        f"Keywords:   {', '.join(e.get('keywords', []))}",
        "Sources:",
    ]
    out += [f"   - {s.get('name')}: {s.get('url')}" for s in e.get("sources", [])]
    out += ["Summary:", textwrap.fill(e.get("summary") or "", 100, initial_indent="   ", subsequent_indent="   "), ""]

text = "\n".join(out)
open("data/feed_report.txt", "w", encoding="utf-8").write(text)
print("\n".join(out[:out.index("=" * 78, 1)] if False else out[:40]))
print(f"\nFull report for {len(feed)} entries: data\\feed_report.txt")