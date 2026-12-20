"""Adds one reviewed link to the feed.
Usage (from the project folder):
    python add_link.py <url>              add a new link
    python add_link.py <url> --replace    rebuild a link that is already in the feed
Refuses to run while a pipeline run is in progress."""
import json
import os
import shutil
import sys
from datetime import datetime, timezone

import pipeline
from groq_writer import add_final_summaries
from nlp_adapter import build_nlp_input
from nlp_processor import process_articles
from og_image import add_images


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    replace = "--replace" in sys.argv
    if len(args) != 1 or not args[0].startswith("http"):
        print("Usage: python add_link.py <url> [--replace]")
        sys.exit(1)
    url = args[0].strip()

    if not pipeline.acquire_lock():
        print("[-] A pipeline run is in progress. Try again in a few minutes.")
        sys.exit(1)
    try:
        entry_id = pipeline.make_id(pipeline.normalize_url(url))
        feed = json.load(open(pipeline.DATA_FILE, encoding="utf-8"))
        exists = any(e.get("id") == entry_id for e in feed)
        if exists and not replace:
            print("[-] That link is already in the feed. Use --replace to rebuild it.")
            return

        now = datetime.now(timezone.utc).isoformat()
        item = {
            "raw_title": url,
            "link": url,
            "raw_summary": "",
            "source": "Community",
            "published": now,
        }
        enriched = pipeline.enrich_with_article_content([item])
        results = process_articles([build_nlp_input(i) for i in enriched])
        ok = [a for a in results if a.get("nlp_status") == "success"]
        if not ok:
            print("[-] Could not read enough text from that page. Nothing changed.")
            return

        ok = add_final_summaries(ok)
        ok = add_images(ok)

        # Only now remove the old entry, so a failed fetch never loses it
        if exists:
            feed = [e for e in feed if e.get("id") != entry_id]
            pipeline.atomic_write_json(
                pipeline.DATA_FILE, feed, indent=2, ensure_ascii=False
            )

        pipeline.merge_nlp_and_save(ok)   # skips the relevance cutoff: you approved it

        seen = pipeline.load_seen()
        seen[pipeline._key(url)] = now    # so the scheduled run never adds it again
        pipeline.save_seen(seen)

        if os.path.isdir(os.path.join("frontend", "public")):
            shutil.copy(
                pipeline.DATA_FILE, os.path.join("frontend", "public", "feed.json")
            )
        print(f"[✓] {'Replaced' if exists else 'Added'}: {ok[0].get('title')}")
    finally:
        pipeline.release_lock()


if __name__ == "__main__":
    main()