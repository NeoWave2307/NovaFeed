"""
Fetch live AI news, trending repos, and daily research papers.
Install: pip install feedparser requests beautifulsoup4
Run:     python live_fetch.py
"""
import feedparser
import requests
from bs4 import BeautifulSoup

RSS_FEEDS = {
    "TLDR AI": "https://bullrich.dev/tldr-rss/feed.rss",
    "arXiv cs.AI": "https://rss.arxiv.org/rss/cs.AI",
    "Hacker News (AI)": "https://news.ycombinator.com/rss",
    "Google DeepMind": "https://deepmind.google/blog/feed/basic/",
    "Takara Daily Papers": "https://papers.takara.ai/api/feed",  # HuggingFace Daily Papers API
}

def fetch_github_trending():
    """Scrapes top trending Python repositories from GitHub."""
    url = "https://github.com/trending/python?since=daily"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    print("--- [GitHub Trending (Python)] ---")
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            print("  ⚠️ Could not fetch GitHub Trending.\n")
            return
            
        soup = BeautifulSoup(response.text, "html.parser")
        repos = soup.select("article.Box-row")[:3]  # Top 3 repos
        
        for repo in repos:
            title_elem = repo.select_one("h2.h3 a")
            desc_elem = repo.select_one("p")
            
            if title_elem:
                repo_name = "".join(title_elem.text.split())
                repo_link = "https://github.com" + title_elem["href"].strip()
                description = desc_elem.text.strip() if desc_elem else "No description provided."
                
                print(f"  Repo:        {repo_name}")
                print(f"  Link:        {repo_link}")
                print(f"  Description: {description[:120]}...\n")
    except Exception as e:
        print(f"  ⚠️ Error parsing GitHub Trending: {e}\n")

def fetch_rss_feeds():
    """Fetches valid RSS & API feeds."""
    headers = {"User-Agent": "AI-News-Aggregator/1.0"}
    
    for name, url in RSS_FEEDS.items():
        print(f"--- [{name}] ---")
        try:
            feed = feedparser.parse(url, request_headers=headers)
            
            if not feed.entries:
                print("  ⚠️ No entries found or feed unreachable.\n")
                continue

            entry = feed.entries[0]
            title = entry.get("title", "No Title").strip()
            link = entry.get("link", "No Link")
            published = entry.get("published", entry.get("updated", "Unknown Date"))

            print(f"  Title:     {title}")
            print(f"  Link:      {link}")
            print(f"  Published: {published}\n")
        except Exception as e:
            print(f"  ⚠️ Error reading feed {name}: {e}\n")

if __name__ == "__main__":
    fetch_github_trending()
    fetch_rss_feeds()