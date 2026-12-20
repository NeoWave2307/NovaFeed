from article_extractor import extract_article
from nlp_adapter import build_nlp_input
from nlp_processor import process_articles

URL = "https://arxiv.org/abs/2612.27557"
r = extract_article(URL)
print("raw text start:", repr(r["text"][:200]))

item = {
    "extraction_status": "success", "article_text": r["text"],
    "content_type": r["content_type"], "link": URL, "canonical_url": URL,
    "raw_title": r["title"], "source": "arXiv cs.AI",
}
out = process_articles([build_nlp_input(item)])[0]
s = out.get("nlp_summary", "")
print("glued:", "cellsand" in s, "| has 'cells and':", "cells and" in s)
print(s[:300])