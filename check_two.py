import json
for e in json.load(open("data/feed.json", encoding="utf-8")):
    if any(k in e["title"] for k in ("gemini-skills", "mempalace")):
        print(e["title"][:60]); print(e["summary"]); print()