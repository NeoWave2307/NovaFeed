"""
Resilient AI News Ingestion Pipeline
Fetches live feeds, filters out ads, processes/scores with Groq (gpt-oss-120b),
and automatically falls back to Gemini on failure.

Fixes applied vs the previous version:
  1. Gemini model name corrected (gemini-3.8-flash does not exist; using the
     "gemini-flash-latest" alias so this stops going stale).
  2. Articles are matched back to their raw source via an explicit
     source_index the LLM must echo, instead of zip() positional pairing,
     which silently mismatches titles/links whenever the LLM drops an item.
"""
import os
import json
import re
import time
import random
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

DATA_FILE = os.path.join("data", "feed.json")
PENDING_FILE = os.path.join("data", "pending.json")
MAX_ITEMS_PER_FEED = 10
# Cap how many NEW items we take on in a single run. The rest wait in
# pending.json for the next scheduled run, instead of being force-fed
# through the rate limit all at once.
MAX_ITEMS_PER_RUN = 20
MAX_RETRIES = 3
HN_KEYWORDS = ["ai", "llm", "claude", "gpt", "openai", "deepmind", "anthropic", "agent", "transformer", "llama"]

RSS_FEEDS = {
    "TLDR AI": "https://bullrich.dev/tldr-rss/feed.rss",
    "arXiv cs.AI": "https://rss.arxiv.org/rss/cs.AI",
    "Hacker News (AI)": "https://news.ycombinator.com/rss",
    "Google DeepMind": "https://deepmind.google/blog/feed/basic/",
    "Takara Daily Papers": "https://papers.takara.ai/api/feed",
}

# FIX 1: real, current model alias. "gemini-3.8-flash" does not exist.
# gemini-flash-latest tracks Google's current recommended flash model,
# so this line doesn't need to be edited every time they rename things.
GEMINI_MODEL = "gemini-flash-latest"
GROQ_MODEL = "openai/gpt-oss-120b"


# --- PYDANTIC SCHEMA FOR LLM RESPONSE ---
class ProcessedArticle(BaseModel):
    source_index: int = Field(description="The 0-based index of this item in the INPUT list you were given. Must match exactly, even for items you judge low-relevance.")
    title: str = Field(description="Clean, concise title summarizing the event.")
    summary: str = Field(description="Exactly 2 sentences detailing what happened and why it matters.")
    category: str = Field(description="Must be one of: 'Model Release', 'Research', 'Tooling', 'Policy', or 'General'.")
    signal_score: int = Field(description="Integer rating 1-10 assessing major impact (10=groundbreaking release, 1=minor detail/noise).")
    cluster_id: str = Field(description="A 3-5 word snake_case identifier to group coverage of the exact same event across multiple sources.")


class LLMAnalysisOutput(BaseModel):
    articles: List[ProcessedArticle]


# --- 1. LIVE DATA INGESTION & SCRAPING ---
def fetch_github_trending() -> List[Dict[str, Any]]:
    url = "https://github.com/trending/python?since=daily"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    items = []
    print("[+] Scraper: Fetching GitHub Trending (Python)...")
    try:
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            repos = soup.select("article.Box-row")[:MAX_ITEMS_PER_FEED]
            for repo in repos:
                title_elem = repo.select_one("h2.h3 a")
                desc_elem = repo.select_one("p")
                if title_elem:
                    repo_name = "".join(title_elem.text.split())
                    repo_link = "https://github.com" + title_elem["href"].strip()
                    description = desc_elem.text.strip() if desc_elem else "No description provided."
                    items.append({
                        "raw_title": f"GitHub Repo: {repo_name}",
                        "link": repo_link,
                        "raw_summary": description,
                        "source": "GitHub Trending",
                        "published": datetime.now(timezone.utc).isoformat()
                    })
    except Exception as e:
        print(f"[-] Error parsing GitHub Trending: {e}")
    return items


def fetch_rss_feeds() -> List[Dict[str, Any]]:
    headers = {"User-Agent": "AI-News-Aggregator/1.0"}
    raw_items = []
    for source_name, feed_url in RSS_FEEDS.items():
        print(f"[+] Feed Fetcher: Reading {source_name}...")
        try:
            feed = feedparser.parse(feed_url, request_headers=headers)
            count = 0
            for entry in feed.entries:
                if count >= MAX_ITEMS_PER_FEED:
                    break
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", entry.get("description", "")).strip()

                if "(Sponsor)" in title or "Sponsor:" in title or ("utm_campaign" in link and "sponsor" in link.lower()):
                    continue

                if source_name == "Hacker News (AI)":
                    title_lower = title.lower()
                    if not any(re.search(rf"\b{kw}\b", title_lower) for kw in HN_KEYWORDS):
                        continue

                raw_items.append({
                    "raw_title": title,
                    "link": link,
                    "raw_summary": summary[:400],
                    "source": source_name,
                    "published": entry.get("published", entry.get("updated", datetime.now(timezone.utc).isoformat()))
                })
                count += 1
        except Exception as e:
            print(f"[-] Error reading {source_name}: {e}")
    return raw_items


# --- 2. RESILIENT AGENT LOGIC (Groq with Gemini Fallback) ---
SYSTEM_PROMPT = """You are an expert AI news editor. Your job is to analyze raw news items, remove noise, rate impact, group identical events, and write crisp summaries. Output must be a valid JSON object matching the requested schema.

You will be given a JSON list called "items", each with an index position (0, 1, 2, ...).

Instructions:
1. For EVERY item in the input list, return exactly one object in "articles", even items unrelated to AI - give those category "General" and signal_score 1 rather than omitting them. The output list length must equal the input list length.
2. Set "source_index" to the item's position in the INPUT list (0-based). This is mandatory and must be accurate - it is how your output gets matched back to its source link.
3. Group items describing the EXACT same underlying event under an identical 'cluster_id' (e.g., 'gemini_3_8_release' or 'openai_hf_incident').
4. Score 'signal_score' (1-10) objectively:
   - 8-10: Major frontier model releases, landmark security/alignment papers, major regulation.
   - 5-7: Hot open-source developer tooling, useful preprints, notable platform updates.
   - 1-4: Minor bugfixes, low-visibility blog posts, opinion pieces, or off-topic items.
5. Keep all summaries strictly to 2 sentences.
6. Return the result in JSON format containing an 'articles' array.
"""


def _build_user_payload(items: List[Dict[str, Any]]) -> str:
    indexed = [{"index": i, **item} for i, item in enumerate(items)]
    return json.dumps({"items": indexed})


# --- RATE-LIMIT HANDLING ---
_RETRY_AFTER_PATTERN = re.compile(r"try again in ([\d.]+)(ms|s)", re.IGNORECASE)


def _parse_retry_after(message: str, default: float) -> float:
    """Groq's 429 body tells you the exact wait, e.g. 'try again in 352.5ms'
    or 'try again in 4.9425s'. Use that instead of guessing."""
    match = _RETRY_AFTER_PATTERN.search(message)
    if not match:
        return default
    value, unit = match.groups()
    seconds = float(value) / 1000 if unit.lower() == "ms" else float(value)
    return seconds + 0.25  # small safety margin


def analyze_items_with_groq(items: List[Dict[str, Any]]) -> Optional[LLMAnalysisOutput]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("[-] GROQ_API_KEY environment variable not set.")
        return None

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Analyze and structure these raw items into JSON format:\n{_build_user_payload(items)}"}
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2
    }

    for attempt in range(1, MAX_RETRIES + 1):
        print(f"[->] Groq attempt {attempt}/{MAX_RETRIES}...")
        try:
            res = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=body, timeout=20)
            if res.status_code == 200:
                content = res.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if "articles" not in parsed and isinstance(parsed, list):
                    parsed = {"articles": parsed}
                return LLMAnalysisOutput(**parsed)

            if res.status_code == 429 and attempt < MAX_RETRIES:
                wait = _parse_retry_after(res.text, default=2 ** attempt)
                print(f"[-] Groq rate-limited. Waiting {wait:.2f}s before retry...")
                time.sleep(wait)
                continue

            print(f"[-] Groq API error (Status {res.status_code}): {res.text}")
            return None
        except Exception as e:
            print(f"[-] Groq execution failed: {e}")
            if attempt < MAX_RETRIES:
                time.sleep(2 ** attempt)
                continue
            return None
    return None


def analyze_items_with_gemini(items: List[Dict[str, Any]]) -> Optional[LLMAnalysisOutput]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("[-] GEMINI_API_KEY environment variable not set.")
        return None

    for attempt in range(1, MAX_RETRIES + 1):
        print(f"[->] FALLBACK ROUTE: Gemini ({GEMINI_MODEL}), attempt {attempt}/{MAX_RETRIES}...")
        try:
            client = genai.Client(api_key=api_key)
            prompt = f"{SYSTEM_PROMPT}\n\nAnalyze and structure these raw items:\n{_build_user_payload(items)}"
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=LLMAnalysisOutput,
                    temperature=0.2
                ),
            )
            return LLMAnalysisOutput.model_validate_json(response.text)
        except Exception as e:
            msg = str(e)
            transient = "503" in msg or "UNAVAILABLE" in msg or "429" in msg
            if transient and attempt < MAX_RETRIES:
                wait = (2 ** attempt) + random.uniform(0, 1)  # backoff + jitter
                print(f"[-] Gemini transiently unavailable. Waiting {wait:.2f}s before retry...")
                time.sleep(wait)
                continue
            print(f"[-] Gemini fallback failed: {e}")
            return None
    return None


def run_resilient_agent(raw_items: List[Dict[str, Any]]) -> Dict[int, ProcessedArticle]:
    """Returns a dict mapping raw_items index -> ProcessedArticle. Any index
    with no entry simply failed this run and will be retried next run via
    the pending queue — nothing is silently discarded."""
    BATCH_SIZE = 10
    by_index: Dict[int, ProcessedArticle] = {}

    for start in range(0, len(raw_items), BATCH_SIZE):
        chunk = raw_items[start:start + BATCH_SIZE]
        output = analyze_items_with_groq(chunk)
        if not output:
            output = analyze_items_with_gemini(chunk)

        if output:
            for article in output.articles:
                global_index = start + article.source_index
                if 0 <= article.source_index < len(chunk):
                    by_index[global_index] = article
                else:
                    print(f"[-] Warning: LLM returned out-of-range source_index {article.source_index}; dropping that entry.")
        else:
            print(f"[-] Warning: Chunk starting at index {start} failed both providers; its {len(chunk)} item(s) will carry over to the next run.")

        # Small pacing gap between batches so we don't immediately slam
        # the next request into the same rate-limit window.
        if start + BATCH_SIZE < len(raw_items):
            time.sleep(1.5)

    return by_index


def load_pending() -> List[Dict[str, Any]]:
    if os.path.exists(PENDING_FILE):
        try:
            with open(PENDING_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_pending(items: List[Dict[str, Any]]):
    os.makedirs(os.path.dirname(PENDING_FILE), exist_ok=True)
    with open(PENDING_FILE, "w") as f:
        json.dump(items, f, indent=2)


# --- 3. DEDUPLICATION & MERGING ENGINE ---
def merge_and_save(raw_items: List[Dict[str, Any]], processed_by_index: Dict[int, ProcessedArticle]):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)

    existing_data = []
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                existing_data = json.load(f)
        except Exception:
            existing_data = []

    cluster_store: Dict[str, Dict[str, Any]] = {item["id"]: item for item in existing_data if "id" in item}

    # FIX 2: match by explicit index instead of zip(), so a dropped or
    # reordered LLM item can never attach the wrong source/link to an article.
    for idx, raw in enumerate(raw_items):
        processed = processed_by_index.get(idx)
        if processed is None:
            continue  # this item had no corresponding LLM output (API failure or gap)

        cid = processed.cluster_id
        source_info = {"name": raw["source"], "url": raw["link"]}

        if cid in cluster_store:
            existing_urls = [s["url"] for s in cluster_store[cid]["sources"]]
            if source_info["url"] not in existing_urls:
                cluster_store[cid]["sources"].append(source_info)
            cluster_store[cid]["signal_score"] = max(cluster_store[cid]["signal_score"], processed.signal_score)
        else:
            cluster_store[cid] = {
                "id": cid,
                "title": processed.title,
                "summary": processed.summary,
                "category": processed.category,
                "signal_score": processed.signal_score,
                "sources": [source_info],
                "updated_at": datetime.now(timezone.utc).isoformat()
            }

    final_feed = sorted(list(cluster_store.values()), key=lambda x: (x["signal_score"], x["updated_at"]), reverse=True)

    with open(DATA_FILE, "w") as f:
        json.dump(final_feed, f, indent=2)

    print(f"[\u2713] Pipeline complete! Written {len(final_feed)} unique merged entities to {DATA_FILE}")


if __name__ == "__main__":
    pending = load_pending()
    fresh = fetch_github_trending() + fetch_rss_feeds()
    print(f"[\u2713] {len(pending)} item(s) carried over from a previous run, {len(fresh)} new item(s) fetched.")

    # Process pending items first (oldest work first), then fill the rest
    # of this run's budget with fresh items. Anything beyond the per-run
    # cap waits for the next scheduled run instead of blowing the TPM limit.
    candidate_items = pending + fresh
    this_run_items = candidate_items[:MAX_ITEMS_PER_RUN]
    deferred_items = candidate_items[MAX_ITEMS_PER_RUN:]

    if this_run_items:
        analysis_by_index = run_resilient_agent(this_run_items)
        merge_and_save(this_run_items, analysis_by_index)

        # Items that failed both providers this run go back into the queue,
        # alongside anything that didn't fit the per-run cap.
        failed_items = [item for i, item in enumerate(this_run_items) if i not in analysis_by_index]
        save_pending(failed_items + deferred_items)
        print(f"[\u2713] {len(failed_items)} item(s) failed and {len(deferred_items)} were deferred; {len(failed_items) + len(deferred_items)} now queued for next run.")
    else:
        print("[-] No items fetched. Exiting pipeline.")
        save_pending(deferred_items)