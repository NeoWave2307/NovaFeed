import json
from article_extractor import extract_article

with open("data/pending.json", encoding="utf-8") as f:
    pending = json.load(f)

# Pick the first record that has extracted text
rec = next(r for r in pending if r.get("article_text"))
url = rec.get("canonical_url") or rec.get("link")
print("URL:", url)

result = extract_article(url)
print("\nReturn type:", type(result).__name__)

if isinstance(result, dict):
    for k, v in result.items():
        preview = str(v)[:80].replace("\n", " ")
        print(f"  {k!r}: {type(v).__name__} -> {preview}")
    text = result.get("article_text") or result.get("text") or result.get("content") or ""
else:
    print(result)
    text = ""

stored = rec.get("article_text", "")
print("\nFresh extractor text length:", len(text))
print("Stored pending.json length: ", len(stored))
print("Identical:", text.strip() == stored.strip())

# Boilerplate check (the arXiv noise from your first NLP test)
for marker in ["Submitted on", "Subjects:", "Cite as", "Download PDF", "View PDF"]:
    print(f"{marker!r} in stored text:", marker in stored)