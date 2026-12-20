import json
from groq_writer import add_final_summaries

items = json.load(open("data/feed.json", encoding="utf-8"))[:2]
for i in items:
    i["final_summary"] = None

for i in add_final_summaries(items):
    print(i["title"][:70])
    print(i["summary_source"], "->", i["final_summary"])
    print()