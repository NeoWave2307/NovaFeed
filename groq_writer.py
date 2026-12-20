"""Optional Groq rewrite: turns each item into a short card summary.
Never blocks publishing. On any failure the item keeps its local summary."""
import json
import os
import time

MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
TIMEOUT_SECONDS = 20
MAX_INPUT_CHARS = 3000
MAX_CONSECUTIVE_FAILURES = 3      # stop calling Groq for this run after 3 failures in a row
PAUSE_BETWEEN_CALLS = 0.5

SYSTEM_PROMPT = (
    "You write short summaries for a computer science and AI news feed. "
    "Write 2 to 3 plain sentences, at most 60 words. "
    "Use only facts that appear in the source material. Do not invent numbers, names or claims. "
    "No hype, no marketing language. "
    "Ignore code, tables, shell commands, setup instructions, markdown headings and "
    "broken or half-finished fragments. "
    "If two words are run together without a space (for example 'cellsand'), write them as separate words. "
    "Output only the summary text."
)


def _load_api_key():
    key = os.environ.get("GROQ_API_KEY")
    if key:
        return key.strip()
    # The scheduled task has no environment variable, so read .env next to this file.
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    try:
        with open(env_path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line.startswith("GROQ_API_KEY"):
                    _, _, value = line.partition("=")
                    return value.strip().strip('"').strip("'")
    except OSError:
        pass
    return None


def _source_text(item):
    brief = item.get("nlp_brief") or item.get("nlp_summary") or item.get("summary") or ""
    if not isinstance(brief, str):
        brief = json.dumps(brief, ensure_ascii=False)
    return brief[:MAX_INPUT_CHARS]


def _clean(text):
    text = (text or "").strip().strip('"').strip()
    return text if 40 <= len(text) <= 600 else None


def _summarise_one(client, item):
    source = _source_text(item)
    if len(source) < 80:
        return None
    user = f"Title: {item.get('title', '')}\n\nSource material:\n{source}"
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
        max_tokens=800,
        reasoning_effort="low",
    )
    return _clean(resp.choices[0].message.content)

def _fill_local(items):
    for item in items:
        if not item.get("final_summary"):
            item["final_summary"] = item.get("nlp_summary") or item.get("summary")
            item["summary_source"] = "local"


def add_final_summaries(items):
    key = _load_api_key()
    if not key:
        print("[-] Groq: no API key found. Using local summaries.")
        _fill_local(items)
        return items
    try:
        from groq import Groq
        client = Groq(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=1)
    except Exception as e:
        print(f"[-] Groq: could not start ({e}). Using local summaries.")
        _fill_local(items)
        return items

    failures, written = 0, 0
    for item in items:
        if failures >= MAX_CONSECUTIVE_FAILURES:
            print("[-] Groq: too many failures in a row. Rest of this run uses local summaries.")
            break
        try:
            text = _summarise_one(client, item)
        except Exception as e:
            failures += 1
            print(f"[-] Groq failed on '{(item.get('title') or '')[:40]}': {e}")
            continue
        failures = 0
        if text:
            item["final_summary"] = text
            item["summary_source"] = "groq"
            written += 1
        time.sleep(PAUSE_BETWEEN_CALLS)

    _fill_local(items)
    print(f"[✓] Groq: {written} of {len(items)} summaries written, the rest use the local summary.")
    return items