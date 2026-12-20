import re
from typing import Dict, Any

from article_extractor import normalize_url

ARXIV_TITLE_PREFIX = re.compile(r"^\s*\[\d{4}\.\d{4,5}(?:v\d+)?\]\s*")
TITLE_SUFFIX = re.compile(
    r"\s*\((?:\d+\s+minute read|Hacker News Thread)\)\s*$", re.IGNORECASE
)
ARXIV_FOOTER = re.compile(r"Bibliographic and Citation Tools|arXivLabs", re.IGNORECASE)
TAKARA_TEAM = re.compile(r";?\s*Takara Ai Frontier Research Team\s*$")
HTML_TAG = re.compile(r"<[^>]+>")

README_WORD_CAP = 250
ARTICLE_WORD_CAP = 3000

# For these sources, the feed's own date is the real "new" date
FEED_DATE_SOURCES = ("GitHub Trending", "arXiv cs.AI", "Takara Daily Papers")


def _strip_leading_title(text: str, title: str) -> str:
    """Drop a first line that just repeats the title, or a bare 'Abstract'."""
    lines = text.split("\n")
    title_l = title.lower().strip()

    while lines:
        first = lines[0].strip().lower()
        if not first:
            lines.pop(0)
            continue
        repeats_title = (
            len(first.split()) >= 3
            and (first in title_l or title_l in first)
        )
        if first == "abstract" or repeats_title:
            lines.pop(0)
        else:
            break

    return "\n".join(lines)


def _drop_headings(text: str) -> str:
    """Remove heading-like lines: short and with no ending punctuation."""
    keep = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        if len(s.split()) <= 16 and not re.search(r'[.!?:]["\')\]]?$', s):
            continue
        keep.append(s)
    return "\n".join(keep)


def _cap(text: str, limit: int) -> str:
    """Cap the word count, cutting back to the last full sentence."""
    words = text.split()
    if len(words) <= limit:
        return text
    cut = " ".join(words[:limit])
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: end + 1] if end > len(cut) * 0.5 else cut


def build_nlp_input(item: Dict[str, Any]) -> Dict[str, Any]:
    """Translate a pipeline / pending.json record into nlp_processor's input."""

    title = (
        item.get("extracted_title")
        or item.get("raw_title")
        or item.get("feed_title")
        or "Untitled"
    )
    title = ARXIV_TITLE_PREFIX.sub("", title).strip()
    title = TITLE_SUFFIX.sub("", title).strip()

    # Clean URL (no tracking parameters, no HTML entities)
    url = item.get("canonical_url") or item.get("link") or ""
    try:
        url = normalize_url(url)
    except Exception:
        pass

    extracted = (
        item.get("extraction_status") == "success"
        and bool(item.get("article_text"))
    )

    if extracted:
        text = _strip_leading_title(item["article_text"], title)

        if item.get("content_type") == "research_paper" or "arxiv.org" in url:
            text = ARXIV_FOOTER.split(text)[0]

        if item.get("content_type") == "research_paper" or "arxiv.org" in url:
            # Abstracts are one paragraph with hard line wraps. Join the lines
            # instead of treating short wrapped lines as headings.
            text = " ".join(text.split())
        else:
            text = _drop_headings(text)
        text_source = "article"

        if item.get("content_type") == "github_repository":
            text = _cap(text, README_WORD_CAP)
        else:
            text = _cap(text, ARTICLE_WORD_CAP)
    else:
        # Extraction failed or never ran: use the feed's own summary
        text = HTML_TAG.sub(" ", item.get("raw_summary") or "")
        text = re.sub(r"\s+", " ", text).strip()
        text_source = "feed_summary"

    author = TAKARA_TEAM.sub("", item.get("author") or "").strip() or None

    if item.get("source") in FEED_DATE_SOURCES:
        published = item.get("published")
    else:
        published = item.get("article_published") or item.get("published")

    return {
        "title": title,
        "url": url,
        "link": item.get("link"),
        "text": text,
        "source": item.get("source"),
        "article_source": item.get("article_source"),
        "author": author,
        "published": published,
        "content_type": item.get("content_type"),
        "word_count": item.get("word_count", 0),
        "canonical_url": item.get("canonical_url"),
        "text_source": text_source,
    }