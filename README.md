# NovaFeed

**Less noise. More signal.**

NovaFeed is a local-first intelligent technical news aggregator that collects, extracts, analyses, ranks, and organizes technical news from multiple sources covering Artificial Intelligence, Computer Science, software engineering, systems, and emerging technologies.

Instead of simply displaying headlines from RSS feeds, NovaFeed retrieves the underlying article content and processes it using locally implemented NLP techniques. An optional LLM-powered layer using Groq further refines the generated summaries.

The objective is to make technical news easier to discover, understand, and prioritize without depending entirely on external AI APIs.

---

## 1. Overview

NovaFeed follows a local-first processing architecture.

It combines:

- Multi-source news collection.
- Automated article extraction.
- Text preprocessing and cleaning.
- Extractive summarization using TextRank.
- Keyword extraction using TF-IDF.
- Rule-based topic classification.
- Technical relevance and impact scoring.
- Duplicate detection and article merging.
- Recency-aware ranking.
- LLM-powered summary refinement using Groq.
- Automated scheduled execution through GitHub Actions.
- Persistent JSON-based storage.

The system is designed to minimize unnecessary external API calls while keeping the news feed updated automatically.

## 2. News Sources

NovaFeed currently collects articles from six sources:

| Source | Content |
|---|---|
| TLDR AI | AI and technology news |
| arXiv cs.AI | Academic AI research papers |
| Hacker News | AI-related technical discussions and articles |
| Google DeepMind | Research announcements and publications |
| Takara Daily Papers | Research papers and technical updates |
| GitHub Trending | Trending Python repositories |

Approximately 10 items are collected from each source per pipeline run.

## 3. System Architecture

NovaFeed follows a modular processing architecture in which each component handles a specific stage of the aggregation workflow.

```text
                    NEWS SOURCES
                         |
                         v
                   pipeline.py
                         |
                         v
                  Queue Management
                         |
                         v
               article_extractor.py
                         |
                         v
                   nlp_adapter.py
                         |
                         v
                  nlp_processor.py
                         |
            +------------+------------+
            |            |            |
         Summary      Keywords     Category
         TextRank      TF-IDF      Matching
            |            |            |
            +------------+------------+
                         |
                         v
                 Relevance & Impact
                         |
                         v
                     ranking.py
                         |
                         v
                 Filtering & Ranking
                         |
                         v
                   groq_writer.py
                         |
                         v
                  Summary Refinement
                         |
                         v
                   feed.json
                         |
                         v
                    NovaFeed UI
```

Automated execution is handled separately through GitHub Actions, which triggers the pipeline according to its configured schedule.

## 4. Core Modules

| Module | Responsibility |
|---|---|
| `pipeline.py` | Coordinates the complete aggregation and processing workflow. |
| `article_extractor.py` | Downloads articles, extracts content and metadata, and normalizes URLs. |
| `nlp_adapter.py` | Prepares extracted content for NLP processing. |
| `nlp_processor.py` | Performs local text analysis, summarization, classification and duplicate detection. |
| `ranking.py` | Handles article IDs, date parsing, scoring and ranking configuration. |
| `groq_writer.py` | Generates refined summaries using the Groq API from locally generated NLP briefs. |

### Supporting Utilities

- `run.py` – Executes the pipeline.
- `view_full.py` – Displays complete article information.
- `show_feed.py` – Inspects published feed data.
- `refresh_leaks.py` – Helps repair and refresh stored data.
- `check_two.py` – Used for targeted data checks.

The separate FastAPI chat endpoint and experimental scripts are not part of the main aggregation pipeline.

## 5. Processing Workflow

### Step 1: Collection

The pipeline retrieves recent articles from all six configured sources.

Each collected record contains information such as:

- Title
- URL
- Source
- Publication date
- Short description or feed-provided content

### Step 2: Queue Management

NovaFeed combines previously pending items with newly collected articles.

It removes:

- Previously processed URLs.
- Duplicate entries within the current batch.
- Articles older than 14 days.

A maximum of 20 items are selected for processing in each run. Remaining items are retained in `pending.json` for subsequent runs.

### Step 3: Article Extraction

`article_extractor.py` retrieves and extracts the actual article content.

The extraction process includes:

- URL normalization and removal of tracking parameters.
- Downloading article pages.
- Extracting readable text using Trafilatura.
- Retrieving metadata such as author, publication date and content type.
- Extracting only the abstract for arXiv papers.
- Removing unnecessary GitHub page content.

If a website blocks extraction through HTTP responses such as 401, 403, 405 or 406, NovaFeed falls back to the description supplied by the original feed.

### Step 4: Text Preparation

`nlp_adapter.py` cleans and prepares the extracted content.

This includes:

- Removing repeated titles and headings.
- Removing unnecessary arXiv footer content.
- Limiting README content to 250 words.
- Limiting other article content to 3,000 words.
- Preserving complete sentences when truncating.
- Selecting the appropriate publication date based on the source.

### Step 5: Local NLP Analysis

The main analysis takes place inside `nlp_processor.py`.

NovaFeed uses the following techniques:

**A. Extractive Summarization — TextRank**

TextRank identifies sentences that are central to an article's content and selects them to form a concise extractive summary.

Code blocks, tables and repeated sentences are excluded to improve summary quality.

**B. Keyword Extraction — TF-IDF**

TF-IDF identifies significant terms based on their importance within the article relative to the processed text.

These keywords help describe the article's technical subject matter.

**C. Topic Classification**

Articles are assigned categories through whole-word keyword matching.

**D. Technical Relevance Scoring**

Each article receives a relevance score between 0 and 100.

The score estimates how strongly the article relates to technical subjects using technical-term density.

**E. Impact Scoring**

Each article receives an impact score between 0 and 100.

The system looks for indicators of measurable results, including numerical improvements, percentages and performance-related expressions.

**F. Duplicate Detection**

Articles are compared using text similarity.

Items with similarity above 0.72 within the same processing batch are flagged as potential duplicates and can be merged under a common entry.

### Step 6: Filtering

Articles are removed if they:

- Contain fewer than 30 words of usable content.
- Are Hacker News discussion threads rather than actual articles.
- Receive a technical relevance score below 20.

### Step 7: Ranking

NovaFeed uses a weighted ranking formula:

\[
\text{Rank Score} =
0.6R + 0.4I - \min(2D,30)
\]

Where:

- \(R\) = Technical relevance score.
- \(I\) = Impact score.
- \(D\) = Article age in days.

The formula prioritizes technical relevance while accounting for measurable impact and recency.

All published articles are re-ranked on each run. Articles older than 14 days are removed from the published feed.

### Step 8: LLM-Powered Summary Refinement

After local NLP processing, the structured NLP brief is passed to `groq_writer.py`.

Groq uses this information to generate a polished two-to-three-sentence summary.

The pipeline maintains separate summary fields:

- `nlp_summary` – The summary generated locally using TextRank.
- `final_summary` – The refined summary generated using Groq.

This approach allows NovaFeed to perform its primary analysis locally while using an external LLM specifically for improving readability.

### Step 9: Publication and Persistence

Processed articles are written to `feed.json`.

Each published entry contains:

- Article ID
- Title and URL
- Source and author
- Publication date
- Content type and word count
- Category and keywords
- Relevance and impact scores
- Ranking score
- NLP summary
- Final summary
- Associated sources for merged articles

The pipeline also updates its persistent state:

| File | Purpose |
|---|---|
| `feed.json` | Stores published articles. |
| `pending.json` | Stores articles waiting for processing. |
| `seen.json` | Tracks previously handled URLs to prevent repeated processing. |

## 6. Automated Execution with GitHub Actions

NovaFeed uses **GitHub Actions** to automate the execution of its news aggregation pipeline.

Instead of requiring manual execution, the pipeline is triggered automatically twice a day through scheduled workflows.

### Execution Schedule

| Schedule | Execution |
|---|---|
| 6:00 AM IST | Morning news aggregation |
| 6:00 PM IST | Evening news aggregation |

The scheduled workflow is configured using GitHub Actions cron expressions.

GitHub Actions uses UTC for scheduled workflows, so the corresponding cron times are:

```yaml
schedule:
  - cron: '30 0 * * *'
  - cron: '30 12 * * *'
```

These correspond to 6:00 AM and 6:00 PM Indian Standard Time (IST).

### Automated Workflow

At each scheduled execution:

1. GitHub Actions triggers the configured workflow.
2. The required Python environment and dependencies are prepared.
3. The NovaFeed pipeline is executed.
4. News sources are fetched and articles are processed.
5. Articles are analysed, filtered, ranked and summarized.
6. Updated feed data is generated.
7. The workflow pushes the resulting changes to the GitHub repository.

This provides a consistent twice-daily refresh cycle without requiring the local development machine to remain running.

*Note: GitHub Actions scheduled workflows can occasionally experience delays depending on GitHub's runner availability.*

## 7. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Core implementation |
| Trafilatura | Article extraction |
| TextRank | Extractive summarization |
| TF-IDF | Keyword extraction |
| NLP and similarity utilities | Text analysis and duplicate detection |
| Groq API | LLM-powered summary refinement |
| JSON | Persistent data storage |
| GitHub Actions | Automated scheduled execution |
| Git and GitHub | Version control and repository management |

The main processing pipeline operates locally, with Groq serving as an optional external LLM service for summary refinement.

## 8. Design Philosophy

NovaFeed is built around three principles:

**Local-first intelligence**

Article analysis, summarization, classification and ranking are performed locally, reducing dependence on external LLM services.

**Modular architecture**

Collection, extraction, preprocessing, analysis and ranking are separated so individual components can be improved without rewriting the entire pipeline.

**Quality over quantity**

NovaFeed aims to surface technically meaningful developments rather than overwhelm readers with an unfiltered stream of headlines.

## 9. Future Scope

Potential areas for further development include:

- Improving semantic similarity and cross-source duplicate detection.
- Enhancing topic classification beyond keyword matching.
- Introducing configurable ranking weights.
- Supporting additional research papers, engineering blogs and technical publications.
- Improving article extraction for websites with restricted access.
- Expanding personalized news discovery and topic preferences.
- Exploring more advanced NLP techniques for technical content understanding.

---

**NovaFeed — Less noise. More signal.**

*A smarter way to keep up with the technologies shaping tomorrow.*
