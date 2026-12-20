import requests
import trafilatura
from article_extractor import extract_article

URL = "https://arxiv.org/abs/2612.27557"

raw = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=20).text
print("raw html glued:        ", "cellsand" in raw)

plain = trafilatura.extract(raw) or ""
print("plain trafilatura glued:", "cellsand" in plain)

result = extract_article(URL)
print("result keys:", list(result.keys()))
for key, value in result.items():
    if isinstance(value, str) and "cellsand" in value:
        print("glued in field:", key)