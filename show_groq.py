import json

for e in json.load(open("data/feed.json", encoding="utf-8")):
    if e.get("summary_source") == "groq":
        print(e["title"])
        print(e["final_summary"])
        print()