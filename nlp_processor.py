from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
"""
NovaFeed NLP Processor
----------------------
Fully local article analysis and extractive summarization.

1. Text cleaning and sentence segmentation
2. TextRank extractive summarization
3. TF-IDF keyword extraction
4. Rule-based technical categorization (whole-word matching)
5. Relevance and impact scoring
6. Duplicate story detection across articles

No external APIs or generative models required.
"""

import re
from typing import Dict, List, Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# ============================================================
# CONFIGURATION
# ============================================================

SUMMARY_TARGET_WORDS = 300
SUMMARY_MAX_WORDS = 400
MAX_KEYWORDS = 12
DUPLICATE_THRESHOLD = 0.72
MIN_WORDS = 30   # below this, there is nothing worth analysing
GENERIC_WORDS = {
    "turn", "available", "business", "ask", "lives", "today", "new",
    "use", "used", "using", "allows", "make", "like", "way", "need",
    "help", "helps", "work", "works", "high", "better", "based",
}
KEYWORD_STOP_WORDS = list(ENGLISH_STOP_WORDS | GENERIC_WORDS)

CATEGORIES = {
    "AI / Machine Learning": [
        "artificial intelligence", "machine learning", "deep learning",
        "neural network", "llm", "large language model", "language model",
        "generative ai", "transformer", "diffusion model",
        "reinforcement learning", "fine tuning", "inference",
        "computer vision", "natural language processing",
        "rag", "retrieval augmented generation", "embedding",
        "agentic", "multimodal", "gpu",
        "ai", "model", "agent", "gemini", "gpt", "claude",
        "video generation", "training",
    ],

    "Systems / Infrastructure": [
        "distributed systems", "cloud computing", "kubernetes",
        "docker", "container", "microservices", "serverless",
        "operating system", "kernel", "memory management",
        "parallel computing", "inference optimization",
        "latency", "throughput", "caching", "database engine",
        "networking", "infrastructure", "compiler",
    ],

    "Software Engineering": [
        "software engineering", "programming language",
        "developer tools", "open source", "github",
        "framework", "library", "api", "debugging",
        "testing", "code generation", "ide",
        "web development", "backend", "frontend",
        "typescript", "python", "rust", "java",
    ],

    "Cybersecurity": [
        "cybersecurity", "vulnerability", "exploit",
        "ransomware", "malware", "encryption",
        "authentication", "zero day", "penetration testing",
        "security patch", "data breach", "cryptography",
        "security", "secure",
    ],

    "Data / Databases": [
        "database", "sql", "nosql", "vector database",
        "data engineering", "data pipeline", "data warehouse",
        "data lake", "query optimization", "postgresql",
        "mongodb", "redis", "analytics", "data processing",
        "ontology", "knowledge graph", "text-to-sql", "semantic",
    ],

    "Robotics / Hardware": [
        "robotics", "robot", "embedded systems",
        "microcontroller", "fpga", "semiconductor",
        "chip architecture", "edge computing",
        "autonomous systems", "sensor", "hardware acceleration",
    ],

    "Research / Computer Science": [
        "algorithm", "computational complexity",
        "computer science", "research paper",
        "benchmark", "optimization", "mathematical model",
        "formal methods", "graph theory", "simulation",
        "scientific computing",
    ],
}


IMPACT_SIGNALS = [
    "breakthrough", "significant improvement", "production",
    "open source", "released", "launches", "benchmark",
    "reduces latency", "reduces memory", "performance improvement",
    "scalable", "real world", "state of the art",
    "widely used", "new architecture", "outperforms",
    "latency reduction", "throughput", "speedup", "faster",
    "outperform", "improvement", "orders of magnitude",
    "cuts", "cut total",
]


def count_term(text_lower: str, term: str) -> int:
    """Whole-word count, so 'ide' no longer matches 'provide'."""
    return len(re.findall(rf"\b{re.escape(term)}s?\b", text_lower))


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text: str) -> str:
    """Normalize whitespace and remove common extraction noise."""

    if not text:
        return ""

    text = str(text)

    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()

CODE_COMMANDS = re.compile(
    r"\b(pip install|pipx install|git clone|docker compose|npm install|uv sync|"
    r"uv run|make install|python manage\.py|curl|claude plugin)\b"
)


def looks_like_code(s: str) -> bool:
    """Code, shell commands and markdown tables are not summary material."""
    if s.count("|") >= 2:
        return True
    symbols = sum(s.count(c) for c in "{}[]=<>_├└│")
    return symbols >= 4 or bool(CODE_COMMANDS.search(s))


def split_sentences(text: str) -> List[str]:
    """Split text into usable sentences, skipping code and repeats."""

    text = clean_text(text)

    if not text:
        return []

    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\[])', text)

    result, seen = [], set()

    for sentence in sentences:
        s = sentence.strip()
        key = s.lower()

        if len(s.split()) < 6 or looks_like_code(s) or key in seen:
            continue

        seen.add(key)
        result.append(s)

    return result
# ============================================================
# TEXTRANK SUMMARIZATION
# ============================================================

def calculate_pagerank(
    similarity_matrix: np.ndarray,
    damping: float = 0.85,
    iterations: int = 50
) -> np.ndarray:
    """Calculate sentence importance using PageRank."""

    size = similarity_matrix.shape[0]

    if size == 0:
        return np.array([])

    similarity_matrix = similarity_matrix.copy()
    np.fill_diagonal(similarity_matrix, 0)

    row_sums = similarity_matrix.sum(axis=1)
    transition = np.zeros_like(similarity_matrix)

    for i in range(size):
        if row_sums[i] > 0:
            transition[i] = similarity_matrix[i] / row_sums[i]
        else:
            transition[i] = np.ones(size) / size

    scores = np.ones(size) / size

    for _ in range(iterations):
        new_scores = (
            (1 - damping) / size
            + damping * transition.T.dot(scores)
        )

        if np.allclose(scores, new_scores, atol=1e-7):
            scores = new_scores
            break

        scores = new_scores

    return scores


def textrank_summary(
    text: str,
    target_words: int = SUMMARY_TARGET_WORDS,
    max_words: int = SUMMARY_MAX_WORDS
) -> str:
    """Select important sentences with TextRank, in original order."""

    sentences = split_sentences(text)

    if not sentences:
        return ""

    if len(sentences) <= 3:
        return " ".join(sentences)

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2)
        )

        sentence_vectors = vectorizer.fit_transform(sentences)
        similarity_matrix = cosine_similarity(sentence_vectors)
        scores = calculate_pagerank(similarity_matrix)
        ranked_indices = np.argsort(scores)[::-1]

        selected = []
        word_count = 0

        for index in ranked_indices:
            sentence = sentences[index]
            sentence_words = len(sentence.split())

            if not selected and sentence_words > max_words:
                selected.append(index)
                break

            if word_count + sentence_words > max_words:
                continue

            selected.append(index)
            word_count += sentence_words

            if word_count >= target_words:
                break

        selected.sort()

        return " ".join(sentences[i] for i in selected)

    except ValueError:
        return " ".join(sentences[:5])


# ============================================================
# TF-IDF KEYWORD EXTRACTION
# ============================================================

def extract_keywords(
    text: str,
    title: str = "",
    limit: int = MAX_KEYWORDS
) -> List[str]:
    """TF-IDF keywords: 1-2 word terms, no generic words, no overlaps."""

    sentences = split_sentences(text) or [clean_text(text)]
    documents = [d for d in ([title] + sentences) if d.strip()]

    if not documents:
        return []

    try:
        vectorizer = TfidfVectorizer(
            stop_words=KEYWORD_STOP_WORDS,
            ngram_range=(1, 2),
            max_features=2000,
            sublinear_tf=True
        )

        matrix = vectorizer.fit_transform(documents)
        scores = np.asarray(matrix.sum(axis=0)).ravel()
        terms = vectorizer.get_feature_names_out()

        ranked = sorted(
            zip(terms, scores),
            key=lambda item: item[1],
            reverse=True
        )

        kept, kept_sets = [], []

        for term, score in ranked:
            term = term.strip()
            words = set(term.split())

            if score <= 0 or len(term) < 3:
                continue
            if all(w.isdigit() for w in words):
                continue
            # Skip if it repeats, or is repeated by, a higher-ranked keyword
            if any(words <= s or s <= words for s in kept_sets):
                continue

            kept.append(term)
            kept_sets.append(words)

            if len(kept) >= limit:
                break

        return kept

    except ValueError:
        return []

# ============================================================
# TECHNICAL CATEGORIZATION
# ============================================================

def categorize_article(
    title: str,
    text: str,
    keywords: List[str]
) -> Dict[str, Any]:
    """Classify articles using deterministic whole-word keyword matching."""

    title_lower = title.lower()
    text_lower = text.lower()
    keyword_text = " ".join(keywords).lower()

    category_scores = {}

    for category, terms in CATEGORIES.items():
        score = 0

        for term in terms:
            if count_term(title_lower, term):
                score += 4

            if count_term(keyword_text, term):
                score += 3

            score += min(count_term(text_lower, term), 5)

        category_scores[category] = score

    best_category = max(category_scores, key=category_scores.get)

    if category_scores[best_category] == 0:
        best_category = "General Computer Science"

    return {
        "category": best_category,
        "category_scores": category_scores
    }


# ============================================================
# RELEVANCE SCORING
# ============================================================

def calculate_relevance(
    title: str,
    text: str,
    keywords: List[str],
    category_scores: Dict[str, int]
) -> float:
    """Relevance (0-100) driven by technical density, not by length."""

    title_lower = title.lower()
    text_lower = text.lower()
    words = max(len(text.split()), 1)

    technical_term_count = sum(
        count_term(text_lower, term)
        for terms in CATEGORIES.values()
        for term in terms
    )
    density = technical_term_count / words * 100
    score = min(density * 6, 45)

    tech_keywords = sum(
        1 for k in keywords
        if any(
            count_term(k, term)
            for terms in CATEGORIES.values()
            for term in terms
        )
    )
    score += min(tech_keywords * 4, 24)

    title_matches = sum(
        1
        for terms in CATEGORIES.values()
        for term in terms
        if count_term(title_lower, term)
    )
    score += min(title_matches * 8, 24)

    if words >= 200:
        score += 5

    return round(min(score, 100), 2)
# ============================================================
# IMPACT SCORING
# ============================================================

def calculate_impact(text: str, title: str) -> float:
    """Heuristic impact from explicit signals and quantified results."""

    combined = f"{title} {text}".lower()
    score = 0.0

    for signal in IMPACT_SIGNALS:
        if signal in combined:
            score += 6

    # Each distinct percentage / percentage-point figure is a result
    pct_results = set(re.findall(
        r"\d+(?:\.\d+)?\s?(?:%|pp\b|percentage points?)",
        combined
    ))
    score += min(len(pct_results) * 5, 20)

    if re.search(r"\b\d+(?:\.\d+)?\s?(ms|seconds|gb|mb|x)\b", combined):
        score += 8

    return round(min(score, 100), 2)


# ============================================================
# MAIN ARTICLE PROCESSOR
# ============================================================

def process_article(article: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process one article.

    Expected input keys: title, url, text, source, content_type (optional).
    """

    result = article.copy()

    title = str(article.get("title") or "Untitled")
    text = (
        article.get("text")
        or article.get("content")
        or article.get("article_text")
        or ""
    )

    text = clean_text(text)

    if len(text.split()) < MIN_WORDS:
        result.update({
            "nlp_summary": "",
            "final_summary": None,
            "keywords": [],
            "category": "General Computer Science",
            "category_scores": {},
            "relevance_score": 0.0,
            "impact_score": 0.0,
            "nlp_brief": None,
            "nlp_status": "insufficient_content"
        })
        return result

    keywords = extract_keywords(text, title)

    classification = categorize_article(title, text, keywords)

    summary = textrank_summary(text)

    relevance = calculate_relevance(
        title, text, keywords, classification["category_scores"]
    )

    # Marketing pages are rarely news: downrank, don't delete
    if article.get("content_type") == "product_page":
        relevance = round(relevance * 0.6, 2)

    impact = calculate_impact(text, title)

    brief = {
        "title": title,
        "category": classification["category"],
        "key_technical_concepts": keywords,
        "important_findings": summary,
        "relevance_score": relevance,
        "impact_score": impact,
        "source": article.get("source", ""),
        "url": article.get("url", "")
    }

    result.update({
        "nlp_summary": summary,
        "final_summary": None,
        "keywords": keywords,
        "category": classification["category"],
        "category_scores": classification["category_scores"],
        "relevance_score": relevance,
        "impact_score": impact,
        "nlp_brief": brief,
        "nlp_status": "success"
    })

    return result


# ============================================================
# BATCH PROCESSING + DUPLICATE DETECTION
# ============================================================

def process_articles(
    articles: List[Dict[str, Any]],
    duplicate_threshold: float = DUPLICATE_THRESHOLD
) -> List[Dict[str, Any]]:
    """
    Process multiple articles and flag likely duplicates.
    Compares title + keywords + summary. Never deletes anything.
    """

    processed = [process_article(article) for article in articles]

    duplicate_texts = [
        " ".join([
            str(a.get("title", "")),
            " ".join(a.get("keywords", [])),
            str(a.get("nlp_summary", ""))
        ])
        for a in processed
    ]

    def _no_duplicates():
        for a in processed:
            a["duplicate_of"] = None
            a["duplicate_similarity"] = 0.0
        return processed

    if len(processed) < 2:
        return _no_duplicates()

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2)
        )
        matrix = vectorizer.fit_transform(duplicate_texts)
        similarities = cosine_similarity(matrix)

    except ValueError:
        return _no_duplicates()

    for i, article in enumerate(processed):

        best_match = None
        best_similarity = 0.0

        for j in range(i):
            similarity = float(similarities[i, j])

            if similarity > best_similarity:
                best_similarity = similarity
                best_match = j

        if best_match is not None and best_similarity >= duplicate_threshold:
            article["duplicate_of"] = (
                processed[best_match].get("url")
                or processed[best_match].get("title")
            )
        else:
            article["duplicate_of"] = None

        article["duplicate_similarity"] = round(best_similarity, 4)

    return processed