import json, re
leak = re.compile(r"git clone|pip install|docker compose|npm install|\|---|\| .* \| .* \|")
for e in json.load(open("data/feed.json", encoding="utf-8")):
    if leak.search(e.get("summary") or ""):
        print("LEAK:", e["title"][:70], "|", (e.get("published_at") or "")[:19])