import json
from article_extractor import extract_article
from nlp_adapter import build_nlp_input
from nlp_processor import process_articles

with open("data/pending.json", encoding="utf-8") as f:
    pending = json.load(f)

picked, seen = [], set()
for r in pending:
    if r.get("source") not in seen and r.get("link"):
        seen.add(r["source"])
        picked.append(r)


def enrich(r):
    r = dict(r)
    res = extract_article(r["link"])      # always fresh, avoids stale arXiv records
    r["extraction_status"] = res.get("status")
    if res.get("status") == "success":
        r["extracted_title"] = res.get("title")
        r["article_text"] = res.get("text", "")
        r["canonical_url"] = res.get("url")
        r["content_type"] = res.get("content_type")
        r["article_published"] = res.get("published")
        r["author"] = res.get("author")
    return r


records = [build_nlp_input(enrich(r)) for r in picked]
results = process_articles(records)

for a in results:
    print("=" * 70)
    print(a["title"][:90])
    print(f"source={a['source']} | type={a.get('content_type')} | "
          f"text_source={a['text_source']} | words={len(a['text'].split())}")
    print(f"category={a['category']} | relevance={a['relevance_score']} | impact={a['impact_score']}")
    print("keywords:", a["keywords"][:8])
    print("summary:", a["nlp_summary"][:600])
    print(f"duplicate_of={a['duplicate_of']} ({a['duplicate_similarity']})")