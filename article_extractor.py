
import html
import json
import re

from urllib.parse import (
    urlsplit,
    urlunsplit,
    parse_qsl,
    urlencode,
)

import requests
import trafilatura
import ftfy


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

REQUEST_TIMEOUT = 20

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# --------------------------------------------------
# 1. URL NORMALIZATION
# --------------------------------------------------

def normalize_url(url):
    """
    Normalize URLs and remove common tracking parameters.
    """

    if not url:
        raise ValueError("URL cannot be empty")

    url = html.unescape(url.strip())

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    parts = urlsplit(url)

    if not parts.netloc:
        raise ValueError("Invalid URL")

    tracking_parameters = {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "accesstoken",
    }

    query_parameters = [
        (key, value)
        for key, value in parse_qsl(
            parts.query,
            keep_blank_values=True
        )
        if not (
            key.lower().startswith("utm_")
            or key.lower() in tracking_parameters
        )
    ]

    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query_parameters),
        ""
    ))


# --------------------------------------------------
# 2. CONTENT CLASSIFICATION
# --------------------------------------------------

def detect_content_type(url, title="", text=""):
    """
    Classify a webpage into one of five content types.
    """

    url = (url or "").lower()
    title = (title or "").lower()
    text = (text or "").lower()

    # Research papers
    if (
        "arxiv.org" in url
        or "/paper/" in url
        or "/papers/" in url
    ):
        return "research_paper"

    # GitHub repositories
    if "github.com" in url:
        path = urlsplit(url).path.strip("/")
        parts = path.split("/")

        if len(parts) >= 2:
            return "github_repository"

    # Product pages
    product_paths = [
        "/pricing",
        "/products",
        "/product",
        "/features",
        "/home",
    ]

    if any(path in url for path in product_paths):
        return "product_page"

    # Engineering blogs and technical announcements
    blog_paths = [
        "/blog/",
        "/engineering/",
        "/research/",
        "/articles/",
        "/posts/",
        "/innovation-and-ai/",
        "/technology/",
        "/developers/",
    ]

    if any(path in url for path in blog_paths):
        return "engineering_blog"

    # Product-page clues
    product_clues = [
        "pricing plans",
        "free trial",
        "request a demo",
        "book a demo",
        "customer testimonials",
        "product features",
    ]

    if sum(clue in text for clue in product_clues) >= 2:
        return "product_page"

    # News article fallback
    if (
        "published" in text
        or "author" in text[:500]
        or " by " in title
    ):
        return "news_article"

    return "news_article"


# --------------------------------------------------
# 3. TEXT CLEANING
# --------------------------------------------------

def clean_content(text):
    """
    Fix encoding issues, normalize whitespace,
    and remove duplicate paragraphs.
    """

    if not text:
        return ""

    # Fix encoding problems
    text = ftfy.fix_text(text)

    # Decode HTML entities
    text = html.unescape(text)

    # Normalize whitespace
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove duplicate paragraphs
    paragraphs = re.split(r"\n\s*\n", text)

    unique_paragraphs = []
    seen_paragraphs = set()

    for paragraph in paragraphs:

        paragraph = paragraph.strip()

        if not paragraph:
            continue

        normalized = re.sub(
            r"\s+", " ", paragraph
        ).strip().lower()

        if normalized in seen_paragraphs:
            continue

        seen_paragraphs.add(normalized)
        unique_paragraphs.append(paragraph)
        
    return "\n\n".join(unique_paragraphs)


# --------------------------------------------------
# 4. CONTENT VALIDATION
# --------------------------------------------------

def validate_content(text):
    """
    Check whether extraction produced meaningful content.
    """

    if not text:
        return False, "No article content extracted"

    words = text.split()

    if len(words) < 10:
        return False, "Extracted content is too short"

    blocked_phrases = [
        "sign in to unlock",
        "subscribe to continue reading",
        "you have reached your free article limit",
        "access denied",
        "please enable javascript",
    ]

    lower_text = text.lower()

    if any(phrase in lower_text for phrase in blocked_phrases):
        return False, "Access restriction detected"

    return True, "Content validated"


# --------------------------------------------------
# 5. ARTICLE EXTRACTION
# --------------------------------------------------

def extract_article(url):
    """
    Download, extract, clean, classify, and validate
    an article.

    Returns a structured dictionary.
    """

    try:
        original_url = normalize_url(url)

    except ValueError as error:
        return {
            "status": "error",
            "error": str(error),
        }

    try:

        # Download webpage
        response = requests.get(
            original_url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()

        final_url = normalize_url(response.url)

        # Extract article using Trafilatura
        extracted = trafilatura.extract(
            response.content,
            url=final_url,
            output_format="json",
            with_metadata=True,
            include_comments=False,
            include_tables=True,
            favor_precision=True,
        )

        if not extracted:
            return {
                "status": "failed",
                "url": final_url,
                "error": "Trafilatura could not extract content",
            }

        # Parse extraction result
        if isinstance(extracted, dict):
            article_data = extracted

        elif isinstance(extracted, str):
            article_data = json.loads(extracted)

        else:
            return {
                "status": "failed",
                "url": final_url,
                "error": (
                    "Unexpected Trafilatura result type: "
                    f"{type(extracted).__name__}"
                ),
            }

        if not isinstance(article_data, dict):
            return {
                "status": "failed",
                "url": final_url,
                "error": "Trafilatura did not return article metadata",
            }

        # Extract metadata
        title = article_data.get("title") or ""
        author = article_data.get("author")
        if "arxiv.org" in final_url:
            names = re.findall(r'name="citation_author"\s+content="([^"]+)"', response.text)
            if names:
                author = "; ".join(names)
        published = article_data.get("date")
        source = article_data.get("sitename")

        raw_text = article_data.get("text") or ""

        # Clean extracted text
        text = clean_content(raw_text)        
        if "arxiv.org" in final_url:
            abstract = extract_arxiv_abstract(text)
            if abstract:
                text = abstract

        if "github.com" in final_url:
                text = strip_github_noise(text)

        # Classify using original URL firs  t
        content_type = detect_content_type(
            original_url,
            title,
            text
        )


        # Check redirected URL if necessary
        if content_type == "news_article":
            content_type = detect_content_type(
                final_url,
                title,
                text
            )

        # Validate extracted content
        is_valid, validation_message = validate_content(text)

        if not is_valid:

            status = (
                "blocked"
                if "Access restriction" in validation_message
                else "failed"
            )

            return {
                "status": status,
                "url": final_url,
                "original_url": original_url,
                "content_type": content_type,
                "title": title,
                "error": validation_message,
            }

        # Successful extraction
        return {
            "status": "success",
            "url": final_url,
            "original_url": original_url,
            "content_type": content_type,
            "title": title,
            "author": author,
            "published": published,
            "source": source,
            "text": text,
            "word_count": len(text.split()),
        }

    except requests.exceptions.Timeout:
        return {
            "status": "failed",
            "url": original_url,
            "error": "Request timed out",
        }

    except requests.exceptions.RequestException as error:
        return {
            "status": "failed",
            "url": original_url,
            "error": f"Request failed: {error}",
        }

    except json.JSONDecodeError as error:
        return {
            "status": "failed",
            "url": original_url,
            "error": f"Invalid JSON from Trafilatura: {error}",
        }

    except Exception as error:
        return {
            "status": "failed",
            "url": original_url,
            "error": f"Unexpected extraction error: {error}",
        }
def extract_arxiv_abstract(text):
    """arXiv abs pages: keep only the abstract paragraph."""
    match = re.search(r"Abstract:\s*(.+?)(?:\n\s*\n|$)", text, re.DOTALL)
    return match.group(1).strip() if match else None

GITHUB_NOISE = re.compile(
    r"You (?:signed in|signed out|switched accounts)[^.]*\.\s*Reload to refresh your session\."
    r"|Dismiss alert|\{\{ message \}\}|Repository navigation",
    re.IGNORECASE,
)

def strip_github_noise(text):
    text = GITHUB_NOISE.sub(" ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()