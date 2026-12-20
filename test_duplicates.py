from article_extractor import extract_article
from nlp_adapter import build_nlp_input
from nlp_processor import process_articles

def rec(url, title=None):
    r = extract_article(url)
    return build_nlp_input({
        "extraction_status": r["status"], "article_text": r.get("text", ""),
        "extracted_title": title or r.get("title"), "canonical_url": r.get("url"),
        "content_type": r.get("content_type"), "source": "test",
    })

a = rec("https://deepmind.google/blog/canos-pst-and-canos-switch-easing-power-grid-congestion/")
b = dict(a, title="DeepMind unveils fast AI for relieving power grid congestion",
         url="https://example.com/copy")
c = rec("https://deepmind.google/blog/gemini-omni-12-flash-fast-and-cost-effective-with-longer-clips/")

for x in process_articles([a, b, c]):
    print(x["title"][:60], "| dup_of:", x["duplicate_of"], "|", x["duplicate_similarity"])