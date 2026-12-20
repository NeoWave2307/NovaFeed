import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, Plus, Menu, Bookmark, Copy, Check } from "lucide-react";
import "./App.css";

// Existing links — unchanged
const DISCORD_URL = "https://discord.gg/hrKKSnUCmX";
const FORM_URL = "https://forms.gle/SXHGn1B8XpTd7sWX7";
const DEFAULT_IMAGE = "/default_preview.svg";

const KEYS = {
  seen: "nova:seen",
  saved: "nova:bookmarks",
  watch: "nova:watch",
  mute: "nova:mute",
};

const TYPE_LABELS = {
  research_paper: "RESEARCH",
  news_article: "NEWS",
  github_repository: "REPO",
  engineering_blog: "BLOG",
};

function load(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v ? JSON.parse(v) : fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage blocked: features just won't persist */
  }
}

function escapeRegex(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// Returns the list of tags that match this article (short tags match whole words only)
function matchedTags(article, tags) {
  if (!tags.length) return [];
  const hay = [article.title, article.summary, article.author, article.publisher]
    .join(" ")
    .toLowerCase();
  return tags.filter((t) =>
    t.length <= 3 ? new RegExp(`\\b${escapeRegex(t)}\\b`).test(hay) : hay.includes(t)
  );
}

function matches(article, tags) {
  return matchedTags(article, tags).length > 0;
}

function toMarkdown(list) {
  return list
    .map((a) => {
      const title = a.title.replace(/[[\]]/g, "");
      const summary = a.summary ? `\n  ${a.summary.replace(/\s+/g, " ")}` : "";
      return `- [${title}](${a.url}) — ${a.publisher}${summary}`;
    })
    .join("\n");
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

function normalize(e) {
  const hasSummary =
    e.summary_source === "groq" || e.summary_source === "local";

  const date = e.published_at ? new Date(e.published_at) : null;
  const words = e.word_count || 0;

  const readable =
    e.content_type === "news_article" ||
    e.content_type === "engineering_blog";

  return {
    id: e.id,
    url: e.url,
    type: TYPE_LABELS[e.content_type] || "OTHER",
    title: (e.title || "").replace(/^GitHub - /, ""),
    author: (e.author || "").trim() || null,
    publisher: (e.site || "").toUpperCase(),
    summary: hasSummary ? e.summary : null,
    image: e.image || null,
    readMins:
      readable && words >= 200
        ? Math.max(1, Math.round(words / 200))
        : null,
    rank: e.rank_score || 0,
    time: date ? date.getTime() : 0,
    date: date
      ? date
          .toLocaleDateString("en-GB", {
            day: "2-digit",
            month: "short",
            year: "numeric",
          })
          .toUpperCase()
      : "",
  };
}

function Preview({ src, title }) {
  const [current, setCurrent] = useState(src || DEFAULT_IMAGE);

  return (
    <img
      src={current}
      alt={`Preview for ${title}`}
      className="article-image"
      loading="lazy"
      onError={() =>
        current !== DEFAULT_IMAGE && setCurrent(DEFAULT_IMAGE)
      }
    />
  );
}

// Discord icon
function DiscordIcon() {
  return (
    <svg
      className="discord-icon"
      viewBox="0 0 24 24"
      width="19"
      height="19"
      fill="currentColor"
      aria-hidden="true"
    >
      <path d="M19.73 5.33a19.9 19.9 0 0 0-4.92-1.52.07.07 0 0 0-.07.03c-.21.38-.44.88-.6 1.27a18.3 18.3 0 0 0-5.28 0c-.16-.4-.4-.9-.61-1.27a.07.07 0 0 0-.07-.03 19.85 19.85 0 0 0-4.92 1.52.06.06 0 0 0-.03.03C.1 9.8-.75 14.12-.33 18.38c0 .02.01.04.03.05a19.98 19.98 0 0 0 6.03 3.04.07.07 0 0 0 .08-.03c.46-.63.87-1.3 1.22-2a.07.07 0 0 0-.04-.1 13.2 13.2 0 0 1-1.89-.9.07.07 0 0 1-.01-.12c.13-.1.25-.2.37-.3a.07.07 0 0 1 .07-.01c3.96 1.81 8.25 1.81 12.16 0a.07.07 0 0 1 .07.01c.12.1.24.2.37.3a.07.07 0 0 1-.01.12c-.6.35-1.23.65-1.89.9a.07.07 0 0 0-.04.1c.36.7.77 1.37 1.22 2a.07.07 0 0 0 .08.03 19.9 19.9 0 0 0 6.04-3.04.07.07 0 0 0 .03-.05c.5-4.92-.84-9.2-3.56-13.02a.06.06 0 0 0-.03-.03ZM8.02 15.4c-1.19 0-2.17-1.09-2.17-2.42 0-1.33.96-2.42 2.17-2.42 1.22 0 2.19 1.1 2.17 2.42 0 1.33-.96 2.42-2.17 2.42Zm8.03 0c-1.19 0-2.17-1.09-2.17-2.42 0-1.33.95-2.42 2.17-2.42 1.22 0 2.19 1.1 2.17 2.42 0 1.33-.95 2.42-2.17 2.42Z" />
    </svg>
  );
}

// `watched` is the list of matching Watch tags (empty list = no match)
function NewsCard({ article, index, isNew, watched, saved, onToggleSave }) {
  const meta = [
    article.author,
    article.publisher,
    article.readMins ? `${article.readMins} MIN READ` : null,
  ].filter(Boolean);

  return (
    <article className={watched.length ? "news-card watched" : "news-card"}>
      <div className="card-index">
        <span>
          <b>{String(index + 1).padStart(2, "0")}</b>
          <span className="slash"> / </span>
          {article.type}
          {isNew && <span className="new-badge">NEW</span>}
          {watched.length > 0 && (
            <span className="watch-badge">
              WATCHING: {watched.join(", ").toUpperCase()}
            </span>
          )}
        </span>
        <span>{article.date}</span>
      </div>

      <div className="card-layout">
        <a
          className="image-link"
          href={article.url}
          target="_blank"
          rel="noreferrer"
        >
          <Preview src={article.image} title={article.title} />
        </a>

        <div className="article-info">
          <h2>
            <a href={article.url} target="_blank" rel="noreferrer">
              {article.title}
            </a>
          </h2>

          <div className="article-meta">
            {meta.map((part, i) => (
              <Fragment key={i}>
                {i > 0 && <span className="meta-dot">·</span>}

                <span
                  className={
                    part === article.publisher ? "source-tag" : ""
                  }
                >
                  {part}
                </span>
              </Fragment>
            ))}
          </div>

          {article.summary && (
            <p className="summary">{article.summary}</p>
          )}

          <div className="card-actions">
            <a
              className="read-link"
              href={article.url}
              target="_blank"
              rel="noreferrer"
            >
              READ ORIGINAL ARTICLE
              <ArrowUpRight size={16} />
            </a>

            <button
              type="button"
              className={saved ? "save-btn on" : "save-btn"}
              onClick={() => onToggleSave(article)}
              aria-pressed={saved}
            >
              <Bookmark size={16} fill={saved ? "currentColor" : "none"} />
              {saved ? "SAVED" : "SAVE"}
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}

function TagInput({ label, hint, tags, onChange }) {
  const [text, setText] = useState("");

  function add() {
    const t = text.trim().toLowerCase();
    if (t && !tags.includes(t)) onChange([...tags, t]);
    setText("");
  }

  return (
    <div className="tag-box">
      <label>{label}</label>
      <div className="tag-row">
        <input
          value={text}
          placeholder={hint}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
        />
        <button type="button" onClick={add}>
          ADD
        </button>
      </div>
      <div className="tags">
        {tags.map((t) => (
          <button
            key={t}
            type="button"
            className="tag"
            onClick={() => onChange(tags.filter((x) => x !== t))}
          >
            {t} ×
          </button>
        ))}
      </div>
    </div>
  );
}

export default function App() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("loading");
  const [sort, setSort] = useState("ranked");
  const [query, setQuery] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [view, setView] = useState("feed");
  const [newOnly, setNewOnly] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  // null = first ever visit (nothing is marked NEW)
  const [seenIds] = useState(() => load(KEYS.seen, null));
  const [bookmarks, setBookmarks] = useState(() => load(KEYS.saved, []));
  const [watch, setWatch] = useState(() => load(KEYS.watch, []));
  const [mute, setMute] = useState(() => load(KEYS.mute, []));
  const itemsRef = useRef([]);

  const seenSet = useMemo(() => new Set(seenIds || []), [seenIds]);
  const savedIds = useMemo(() => new Set(bookmarks.map((b) => b.id)), [bookmarks]);

  useEffect(() => {
    fetch(`/feed.json?t=${Date.now()}`)
      .then((r) => {
        if (!r.ok) throw new Error("bad response");
        return r.json();
      })
      .then((data) => {
        const list = data.map(normalize);
        itemsRef.current = list;
        setItems(list);
        setStatus("ready");
      })
      .catch(() => setStatus("error"));
  }, []);

  // Remember what you have seen when you leave the page
  useEffect(() => {
    const persist = () => {
      if (itemsRef.current.length) {
        save(KEYS.seen, itemsRef.current.map((a) => a.id));
      }
    };
    const onHide = () => {
      if (document.visibilityState === "hidden") persist();
    };
    window.addEventListener("pagehide", persist);
    document.addEventListener("visibilitychange", onHide);
    return () => {
      window.removeEventListener("pagehide", persist);
      document.removeEventListener("visibilitychange", onHide);
    };
  }, []);

  useEffect(() => {
    save(KEYS.saved, bookmarks);
  }, [bookmarks]);
  useEffect(() => {
    save(KEYS.watch, watch);
  }, [watch]);
  useEffect(() => {
    save(KEYS.mute, mute);
  }, [mute]);

  const newCount = useMemo(
    () => (seenIds === null ? 0 : items.filter((a) => !seenSet.has(a.id)).length),
    [items, seenIds, seenSet]
  );

  function toggleSave(article) {
    setBookmarks((prev) =>
      prev.some((b) => b.id === article.id)
        ? prev.filter((b) => b.id !== article.id)
        : [{ ...article, savedAt: Date.now() }, ...prev]
    );
  }

  const { visible, hidden } = useMemo(() => {
    const q = query.trim().toLowerCase();
    let list = view === "saved" ? bookmarks : items;

    if (q) {
      list = list.filter((a) =>
        [a.title, a.summary, a.author, a.publisher]
          .join(" ")
          .toLowerCase()
          .includes(q)
      );
    }

    let hiddenCount = 0;
    if (view === "feed") {
      list = list.filter((a) => {
        const m = matches(a, mute);
        if (m) hiddenCount += 1;
        return !m;
      });
      if (newOnly) {
        list = list.filter((a) => seenIds !== null && !seenSet.has(a.id));
      }
    }

    const sorted = [...list].sort((a, b) =>
      sort === "ranked" ? b.rank - a.rank : b.time - a.time
    );
    return { visible: sorted, hidden: hiddenCount };
  }, [items, bookmarks, view, query, sort, mute, newOnly, seenIds, seenSet]);

  async function copyMarkdown() {
    const ok = await copyText(toMarkdown(visible));
    setCopied(ok);
    if (ok) setTimeout(() => setCopied(false), 2000);
  }

  const headingLeft =
    view === "saved"
      ? "SAVED ON THIS DEVICE"
      : sort === "ranked"
      ? "TOP RANKED"
      : "NEWEST FIRST";

  return (
    <div className="app">
      {/* Single ambient background */}
      <div className="ambient" aria-hidden="true" />

      <header className="header">
        <a href="/" className="logo" aria-label="NovaFeed home">
          <img src="/logo.png" alt="NovaFeed" className="logo-img" />
        </a>

        <nav className={menuOpen ? "nav nav-open" : "nav"}>
          <a
            className="submit-link"
            href={FORM_URL}
            target="_blank"
            rel="noreferrer"
          >
            <Plus size={16} />
            SUBMIT A LINK
          </a>

          <a
            className="discord-link"
            href={DISCORD_URL}
            target="_blank"
            rel="noreferrer"
          >
            <DiscordIcon />
            GET ALERTS
            <ArrowUpRight size={15} />
          </a>
        </nav>

        <button
          className="menu-button"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="Toggle navigation"
          aria-expanded={menuOpen}
        >
          <Menu size={22} />
        </button>
      </header>

      <section className="intro">
        <div>
          <div className="eyebrow">
            <span className="live-dot" />
            LIVE INTELLIGENCE FEED
          </div>

          <h1>
            Signals from
            <br />
            <span>the AI frontier.</span>
          </h1>

          <p>
            A curated index of developments shaping artificial
            intelligence. No noise. Just the signal.
          </p>
        </div>

        <div className="feed-counter">
          <span>INDEX</span>
          <strong>{String(visible.length).padStart(2, "0")}</strong>
          <span>ENTRIES</span>
        </div>
      </section>

      <div className="controls">
        <input
          className="search"
          type="search"
          placeholder="SEARCH THE ARCHIVE"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Search"
        />

        <div className="sort-toggle">
          <button
            className={sort === "ranked" ? "on" : ""}
            onClick={() => setSort("ranked")}
          >
            RANKED
          </button>

          <button
            className={sort === "newest" ? "on" : ""}
            onClick={() => setSort("newest")}
          >
            NEWEST
          </button>
        </div>
      </div>

      <div className="toolbar">
        <button
          type="button"
          className={view === "saved" ? "tool-btn on" : "tool-btn"}
          onClick={() => setView(view === "saved" ? "feed" : "saved")}
        >
          <Bookmark size={15} /> SAVED ({bookmarks.length})
        </button>

        {view === "feed" && (
          <button
            type="button"
            className={newOnly ? "tool-btn on" : "tool-btn"}
            onClick={() => setNewOnly(!newOnly)}
          >
            NEW ONLY ({newCount})
          </button>
        )}

        {view === "feed" && (
          <button
            type="button"
            className={panelOpen ? "tool-btn on" : "tool-btn"}
            onClick={() => setPanelOpen(!panelOpen)}
          >
            WATCH &amp; MUTE ({watch.length + mute.length})
          </button>
        )}

        {view === "saved" && visible.length > 0 && (
          <button type="button" className="tool-btn" onClick={copyMarkdown}>
            {copied ? <Check size={15} /> : <Copy size={15} />}
            {copied ? "COPIED" : "COPY AS MARKDOWN"}
          </button>
        )}
      </div>

      {view === "feed" && panelOpen && (
        <div className="filters-panel">
          <TagInput
            label="WATCH (HIGHLIGHT)"
            hint="e.g. agents, robotics"
            tags={watch}
            onChange={setWatch}
          />
          <TagInput
            label="MUTE (HIDE)"
            hint="e.g. crypto, trading"
            tags={mute}
            onChange={setMute}
          />
        </div>
      )}

      <div className="feed-heading">
        <span>{headingLeft}</span>
        <span>{hidden > 0 ? `${hidden} HIDDEN BY MUTE` : "2026"}</span>
      </div>

      <section className="feed">
        {status === "loading" && <p className="state-msg">LOADING FEED…</p>}

        {status === "error" && (
          <p className="state-msg">COULD NOT LOAD THE FEED.</p>
        )}

        {status === "ready" && visible.length === 0 && (
          <p className="state-msg">
            {view === "saved" ? "NOTHING SAVED YET." : "NOTHING MATCHES."}
          </p>
        )}

        {visible.map((article, index) => (
          <NewsCard
            key={article.id}
            article={article}
            index={index}
            isNew={view === "feed" && seenIds !== null && !seenSet.has(article.id)}
            watched={matchedTags(article, watch)}
            saved={savedIds.has(article.id)}
            onToggleSave={toggleSave}
          />
        ))}
      </section>

      <footer className="footer">
        <span>NOVAFEED © 2026</span>
        <span>BUILT FOR THE CURIOUS.</span>
      </footer>
    </div>
  );
}