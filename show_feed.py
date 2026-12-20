import json
feed = json.load(open("data/feed.json", encoding="utf-8"))
for e in feed[:15]:
    date = (e.get("published_at") or e.get("updated_at") or "")[:10]
    print(f"{e['rank_score']:6.1f}  rel={e['relevance_score']:5.1f}  "
          f"imp={e['impact_score']:5.1f}  {date}  {e.get('category')} | {e['title'][:55]}")