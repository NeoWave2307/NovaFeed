from article_extractor import extract_article
from nlp_adapter import build_nlp_input
from nlp_processor import process_articles

url = "https://finance.yahoo.com/technology/ai/articles/mark-cuban-says-facebook-knowingly-213000020.html"
r = extract_article(url)
rec = build_nlp_input({
    "extraction_status": r["status"], "article_text": r.get("text", ""),
    "extracted_title": r.get("title"), "canonical_url": r.get("url"),
    "content_type": r.get("content_type"), "source": "Hacker News (AI)",
})
x = process_articles([rec])[0]
print(x["title"][:80])
print("category:", x["category"], "| relevance:", x["relevance_score"], "| impact:", x["impact_score"])
print("keywords:", x["keywords"])