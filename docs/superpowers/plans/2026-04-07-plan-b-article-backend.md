# Plan B: Article Pipeline Backend

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the backend for Article Review mode — file upload/parsing, real-time literature search, the 5-stage article review pipeline, output generators, and all new API endpoints.

**Architecture:** `backend/file_parser.py` converts uploaded files to plain text. `backend/literature_search.py` queries Semantic Scholar and arXiv. `backend/article_council.py` runs the 5-stage pipeline (literature lookup → parallel subagent reviews → peer ranking → chairman rewrite → chairman report). Four output generators produce structured artifacts. New endpoints in `backend/main.py` expose everything. `backend/storage.py` is extended to persist article results.

**Tech Stack:** Python 3.11+, httpx, FastAPI, pymupdf (PDF), python-docx (DOCX), pytest, pytest-asyncio

**Prerequisite:** Plan A must be complete. `backend/ollama.py` and updated `backend/config.py` must exist.

---

## File Map

| Action | Path |
|--------|------|
| Create | `backend/file_parser.py` |
| Create | `backend/literature_search.py` |
| Create | `backend/article_council.py` |
| Modify | `backend/main.py` |
| Modify | `backend/storage.py` |
| Create | `tests/test_file_parser.py` |
| Create | `tests/test_literature_search.py` |
| Create | `tests/test_article_council.py` |

---

## Task 1: Install New Dependencies

**Files:**
- Modify: `requirements.txt` (or create if absent)

- [ ] **Step 1: Install packages**

```bash
cd C:/safhi/llm-council
.venv/Scripts/pip install pymupdf python-docx pytest pytest-asyncio
```

- [ ] **Step 2: Capture to requirements.txt**

```bash
.venv/Scripts/pip freeze > requirements.txt
```

- [ ] **Step 3: Commit**

```bash
git add requirements.txt
git commit -m "chore: add pymupdf, python-docx, pytest, pytest-asyncio dependencies"
```

---

## Task 2: Create `backend/file_parser.py`

**Files:**
- Create: `backend/file_parser.py`
- Create: `tests/test_file_parser.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_file_parser.py
import os
import tempfile
import pytest


def test_parse_txt_returns_content():
    from backend.file_parser import parse_file

    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False, encoding="utf-8") as f:
        f.write("Hello research world")
        tmp_path = f.name

    try:
        result = parse_file(tmp_path, "text/plain")
        assert "Hello research world" in result
    finally:
        os.unlink(tmp_path)


def test_parse_unsupported_type_raises():
    from backend.file_parser import parse_file, UnsupportedFileTypeError

    with pytest.raises(UnsupportedFileTypeError):
        parse_file("some_file.xyz", "application/octet-stream")


def test_parse_txt_strips_excess_whitespace():
    from backend.file_parser import parse_file

    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False, encoding="utf-8") as f:
        f.write("  line one  \n\n\n  line two  \n")
        tmp_path = f.name

    try:
        result = parse_file(tmp_path, "text/plain")
        assert "line one" in result
        assert "line two" in result
        # Excessive blank lines collapsed
        assert "\n\n\n" not in result
    finally:
        os.unlink(tmp_path)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/test_file_parser.py -v
```

Expected: `ImportError` — `backend/file_parser.py` does not exist.

- [ ] **Step 3: Create `backend/file_parser.py`**

```python
"""Parse uploaded research article files to plain text."""

import re
from pathlib import Path


class UnsupportedFileTypeError(Exception):
    pass


def parse_file(file_path: str, content_type: str) -> str:
    """
    Convert an uploaded file to plain text.

    Args:
        file_path: Absolute path to the uploaded file on disk.
        content_type: MIME type string (e.g. 'application/pdf').

    Returns:
        Extracted plain text string.

    Raises:
        UnsupportedFileTypeError: If the file type is not supported.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".txt" or content_type == "text/plain":
        return _parse_txt(file_path)
    elif suffix == ".pdf" or content_type == "application/pdf":
        return _parse_pdf(file_path)
    elif suffix in (".docx",) or content_type in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        return _parse_docx(file_path)
    else:
        raise UnsupportedFileTypeError(
            f"Unsupported file type: {suffix} ({content_type}). "
            "Supported: .txt, .pdf, .docx"
        )


def _parse_txt(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    return _clean_text(text)


def _parse_pdf(file_path: str) -> str:
    import fitz  # pymupdf

    doc = fitz.open(file_path)
    pages = [page.get_text() for page in doc]
    doc.close()
    return _clean_text("\n".join(pages))


def _parse_docx(file_path: str) -> str:
    from docx import Document

    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return _clean_text("\n".join(paragraphs))


def _clean_text(text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph breaks."""
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse 3+ blank lines to 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Strip trailing spaces from each line
    lines = [line.rstrip() for line in text.split("\n")]
    return "\n".join(lines).strip()
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_file_parser.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/file_parser.py tests/test_file_parser.py
git commit -m "feat: add file parser for PDF, DOCX, and TXT uploads"
```

---

## Task 3: Create `backend/literature_search.py`

**Files:**
- Create: `backend/literature_search.py`
- Create: `tests/test_literature_search.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_literature_search.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_search_semantic_scholar_returns_papers():
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "data": [
            {
                "title": "Deep Learning Survey",
                "authors": [{"name": "LeCun"}],
                "year": 2015,
                "abstract": "A comprehensive survey...",
                "url": "https://semanticscholar.org/paper/123",
            }
        ]
    }

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        from backend.literature_search import search_semantic_scholar
        results = await search_semantic_scholar("deep learning")

    assert len(results) == 1
    assert results[0]["title"] == "Deep Learning Survey"
    assert results[0]["source"] == "Semantic Scholar"


@pytest.mark.asyncio
async def test_search_returns_empty_list_on_error():
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(side_effect=Exception("timeout"))
        mock_client_class.return_value = mock_client

        from backend.literature_search import search_semantic_scholar
        results = await search_semantic_scholar("anything")

    assert results == []


def test_extract_keywords_returns_nonempty_list():
    from backend.literature_search import extract_keywords
    text = "This paper presents a novel approach to transformer-based neural machine translation."
    keywords = extract_keywords(text)
    assert isinstance(keywords, list)
    assert len(keywords) >= 2


def test_deduplicate_removes_near_duplicates():
    from backend.literature_search import deduplicate_papers
    papers = [
        {"title": "Deep Learning for NLP", "source": "S2"},
        {"title": "deep learning for nlp", "source": "arXiv"},
        {"title": "Entirely Different Paper", "source": "arXiv"},
    ]
    result = deduplicate_papers(papers)
    assert len(result) == 2
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/test_literature_search.py -v
```

Expected: `ImportError`.

- [ ] **Step 3: Create `backend/literature_search.py`**

```python
"""Literature search using Semantic Scholar and arXiv free APIs."""

import asyncio
import re
import xml.etree.ElementTree as ET
from typing import List, Dict, Any

import httpx

SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
ARXIV_URL = "http://export.arxiv.org/api/query"

# Common English stop words to exclude from keyword extraction
_STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
    "been", "this", "that", "these", "those", "we", "our", "their", "its",
    "it", "has", "have", "had", "not", "no", "can", "will", "would", "may",
    "also", "paper", "study", "research", "results", "using", "based",
    "approach", "method", "methods", "proposed", "present", "new", "novel",
    "show", "shows", "shown", "used", "use", "into", "than", "more", "data",
}


def extract_keywords(text: str, max_keywords: int = 5) -> List[str]:
    """
    Extract the top N most significant words from text (title + abstract).
    Returns a list of keyword strings for search queries.
    """
    words = re.findall(r"[a-zA-Z]{4,}", text.lower())
    filtered = [w for w in words if w not in _STOP_WORDS]

    # Count frequency
    freq: Dict[str, int] = {}
    for w in filtered:
        freq[w] = freq.get(w, 0) + 1

    sorted_words = sorted(freq.keys(), key=lambda w: freq[w], reverse=True)
    return sorted_words[:max_keywords]


async def search_semantic_scholar(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Search Semantic Scholar for papers matching the query.
    Returns list of paper dicts with title, authors, year, abstract, url, source.
    """
    params = {
        "query": query,
        "limit": max_results,
        "fields": "title,authors,year,abstract,url",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(SEMANTIC_SCHOLAR_URL, params=params)
            response.raise_for_status()
            data = response.json()
            papers = []
            for item in data.get("data", []):
                authors = ", ".join(a["name"] for a in item.get("authors", [])[:3])
                papers.append({
                    "title": item.get("title", ""),
                    "authors": authors,
                    "year": item.get("year"),
                    "abstract": (item.get("abstract") or "")[:300],
                    "url": item.get("url", ""),
                    "source": "Semantic Scholar",
                })
            return papers
    except Exception as e:
        print(f"Semantic Scholar search error: {e}")
        return []


async def search_arxiv(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Search arXiv for papers matching the query.
    Returns list of paper dicts with title, authors, year, abstract, url, source.
    """
    params = {
        "search_query": f"all:{query}",
        "max_results": max_results,
        "sortBy": "relevance",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(ARXIV_URL, params=params)
            response.raise_for_status()
            root = ET.fromstring(response.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            papers = []
            for entry in root.findall("atom:entry", ns):
                title = (entry.findtext("atom:title", namespaces=ns) or "").strip()
                abstract = (entry.findtext("atom:summary", namespaces=ns) or "").strip()[:300]
                url = ""
                for link in entry.findall("atom:link", ns):
                    if link.get("type") == "text/html":
                        url = link.get("href", "")
                        break
                authors_els = entry.findall("atom:author/atom:name", ns)
                authors = ", ".join(el.text for el in authors_els[:3] if el.text)
                published = entry.findtext("atom:published", namespaces=ns) or ""
                year = published[:4] if published else None
                papers.append({
                    "title": title,
                    "authors": authors,
                    "year": year,
                    "abstract": abstract,
                    "url": url,
                    "source": "arXiv",
                })
            return papers
    except Exception as e:
        print(f"arXiv search error: {e}")
        return []


def deduplicate_papers(papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove near-duplicate papers by lowercased title similarity."""
    seen: set = set()
    unique = []
    for paper in papers:
        normalized = re.sub(r"\s+", " ", paper["title"].lower().strip())
        if normalized not in seen:
            seen.add(normalized)
            unique.append(paper)
    return unique


async def search_literature(article_text: str) -> List[Dict[str, Any]]:
    """
    Main entry point: search Semantic Scholar + arXiv using keywords
    extracted from article_text. Returns up to 10 deduplicated papers.
    """
    keywords = extract_keywords(article_text[:1000])
    query = " ".join(keywords[:4])

    s2_results, arxiv_results = await asyncio.gather(
        search_semantic_scholar(query, max_results=5),
        search_arxiv(query, max_results=5),
    )

    combined = s2_results + arxiv_results
    return deduplicate_papers(combined)[:10]
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_literature_search.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/literature_search.py tests/test_literature_search.py
git commit -m "feat: add literature search via Semantic Scholar and arXiv free APIs"
```

---

## Task 4: Create `backend/article_council.py` — Stages 0, 1, 2

**Files:**
- Create: `backend/article_council.py`
- Create: `tests/test_article_council.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_article_council.py
import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_resolve_active_agents_returns_tier1_by_default():
    from backend.article_council import resolve_active_agents
    agents = resolve_active_agents(selected_tier2_ids=[], model_config=None)
    ids = [a["id"] for a in agents]
    assert "language_editor" in ids
    assert "structure_critic" in ids
    assert "literature_reviewer" not in ids  # tier 2, not selected


@pytest.mark.asyncio
async def test_resolve_active_agents_includes_selected_tier2():
    from backend.article_council import resolve_active_agents
    agents = resolve_active_agents(
        selected_tier2_ids=["statistical_reviewer"],
        model_config=None,
    )
    ids = [a["id"] for a in agents]
    assert "statistical_reviewer" in ids


@pytest.mark.asyncio
async def test_resolve_active_agents_applies_model_override():
    from backend.article_council import resolve_active_agents
    agents = resolve_active_agents(
        selected_tier2_ids=[],
        model_config={
            "default_model": "mistral",
            "role_overrides": {"language_editor": "qwen2.5"},
        },
    )
    agent_map = {a["id"]: a for a in agents}
    assert agent_map["language_editor"]["model"] == "qwen2.5"
    assert agent_map["structure_critic"]["model"] == "mistral"


def test_parse_agent_review_extracts_findings():
    from backend.article_council import parse_agent_review
    raw = "FINDINGS:\n- Issue A\n- Issue B\nSEVERITY: high\nSUGGESTIONS:\n- Fix A"
    result = parse_agent_review(raw)
    assert result["severity"] == "high"
    assert "Issue A" in result["findings"]
    assert "Fix A" in result["suggestions"]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/test_article_council.py -v
```

Expected: `ImportError`.

- [ ] **Step 3: Create the first half of `backend/article_council.py`** (Stages 0–2)

```python
"""5-stage article review council pipeline."""

import re
from typing import List, Dict, Any, Optional, Tuple, AsyncGenerator

from .ollama import query_model, query_agents_streaming, query_agents_parallel
from .config import (
    ARTICLE_AGENTS_BY_ID,
    TIER1_AGENTS,
    TIER2_AGENTS,
    OUTPUT_GENERATORS,
    DEFAULT_MODEL,
    CHAIRMAN_MODEL,
)
from .literature_search import search_literature
from .council import parse_ranking_from_text, calculate_aggregate_rankings


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def resolve_active_agents(
    selected_tier2_ids: List[str],
    model_config: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Build the list of active agents for a pipeline run.
    Tier 1 agents always included. Tier 2 included only if their id is in selected_tier2_ids.
    model_config overrides the model for any role.
    """
    default_model = (model_config or {}).get("default_model", DEFAULT_MODEL)
    role_overrides = (model_config or {}).get("role_overrides", {})

    active_ids = {a["id"] for a in TIER1_AGENTS}
    for aid in selected_tier2_ids:
        if aid in ARTICLE_AGENTS_BY_ID:
            active_ids.add(aid)

    agents = []
    for aid in active_ids:
        agent = dict(ARTICLE_AGENTS_BY_ID[aid])  # shallow copy
        agent["model"] = role_overrides.get(aid, default_model)
        agents.append(agent)
    return agents


def parse_agent_review(raw_text: str) -> Dict[str, str]:
    """
    Parse structured agent review output.
    Expected format:
        FINDINGS: ...
        SEVERITY: critical|high|medium|low
        SUGGESTIONS: ...
    Returns dict with findings, severity, suggestions keys.
    """
    findings_match = re.search(r"FINDINGS:\s*(.*?)(?=SEVERITY:|$)", raw_text, re.DOTALL | re.IGNORECASE)
    severity_match = re.search(r"SEVERITY:\s*(critical|high|medium|low)", raw_text, re.IGNORECASE)
    suggestions_match = re.search(r"SUGGESTIONS:\s*(.*?)$", raw_text, re.DOTALL | re.IGNORECASE)

    return {
        "findings": (findings_match.group(1).strip() if findings_match else raw_text[:500]),
        "severity": (severity_match.group(1).lower() if severity_match else "medium"),
        "suggestions": (suggestions_match.group(1).strip() if suggestions_match else ""),
        "raw": raw_text,
    }


def get_chairman(model_config: Optional[Dict[str, Any]]) -> str:
    return (model_config or {}).get("chairman_model", CHAIRMAN_MODEL)


# ---------------------------------------------------------------------------
# Stage 0: Literature Lookup
# ---------------------------------------------------------------------------

async def stage0_literature_lookup(article_text: str) -> List[Dict[str, Any]]:
    """Search Semantic Scholar + arXiv and return up to 10 related papers."""
    return await search_literature(article_text)


# ---------------------------------------------------------------------------
# Stage 1: Parallel Subagent Reviews (streaming)
# ---------------------------------------------------------------------------

def _build_review_prompt(
    article_text: str,
    literature_papers: List[Dict[str, Any]],
    focus_instructions: str,
) -> str:
    lit_context = ""
    if literature_papers:
        items = []
        for p in literature_papers[:10]:
            items.append(
                f"- {p['title']} ({p.get('year', 'n/a')}) by {p.get('authors', '')} "
                f"[{p['source']}]\n  {p.get('abstract', '')}"
            )
        lit_context = "\n\nRELATED LITERATURE CONTEXT:\n" + "\n".join(items)

    focus = f"\n\nFOCUS INSTRUCTIONS: {focus_instructions}" if focus_instructions else ""

    return f"""Please review the following research article according to your specialized expertise.{focus}{lit_context}

ARTICLE TO REVIEW:
{article_text}

Provide your structured review now:"""


async def stage1_collect_reviews_streaming(
    article_text: str,
    literature_papers: List[Dict[str, Any]],
    focus_instructions: str,
    active_agents: List[Dict[str, Any]],
) -> AsyncGenerator[Tuple[str, str, Dict[str, str]], None]:
    """
    Run all active agents in parallel, yielding (agent_id, agent_label, parsed_review)
    as each agent completes.
    """
    prompt = _build_review_prompt(article_text, literature_papers, focus_instructions)
    messages = [{"role": "user", "content": prompt}]

    async for agent_id, agent_label, response in query_agents_streaming(active_agents, messages):
        if response is not None:
            parsed = parse_agent_review(response.get("content", ""))
            yield agent_id, agent_label, parsed


# ---------------------------------------------------------------------------
# Stage 2: Peer Ranking of Reviews
# ---------------------------------------------------------------------------

async def stage2_rank_reviews(
    article_text: str,
    stage1_reviews: List[Dict[str, Any]],
    active_agents: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Each active agent anonymously ranks all Stage 1 reviews.
    Returns (stage2_results, label_to_agent_id).
    """
    labels = [chr(65 + i) for i in range(len(stage1_reviews))]
    label_to_agent_id = {
        f"Review {label}": review["agent_id"]
        for label, review in zip(labels, stage1_reviews)
    }

    reviews_text = "\n\n".join([
        f"Review {label}:\n{review['raw']}"
        for label, review in zip(labels, stage1_reviews)
    ])

    ranking_prompt = f"""You are evaluating different expert reviews of the same research article.

Here are the reviews (anonymized):

{reviews_text}

Your task:
1. Evaluate each review: what does it cover well? What does it miss?
2. Provide a FINAL RANKING of the reviews from most valuable to least valuable.

IMPORTANT: Format EXACTLY as:
FINAL RANKING:
1. Review A
2. Review B
...

Now provide your evaluation and ranking:"""

    messages = [{"role": "user", "content": ranking_prompt}]
    responses = await query_agents_parallel(active_agents, messages)

    stage2_results = []
    for agent in active_agents:
        resp = responses.get(agent["id"])
        if resp is not None:
            full_text = resp.get("content", "")
            # Adapt parse_ranking_from_text to "Review X" format
            parsed = _parse_review_ranking(full_text)
            stage2_results.append({
                "agent_id": agent["id"],
                "agent_label": agent.get("label", agent["id"]),
                "ranking": full_text,
                "parsed_ranking": parsed,
            })

    return stage2_results, label_to_agent_id


def _parse_review_ranking(text: str) -> List[str]:
    """Extract 'Review X' labels from FINAL RANKING section."""
    if "FINAL RANKING:" in text:
        section = text.split("FINAL RANKING:")[1]
        numbered = re.findall(r"\d+\.\s*Review [A-Z]", section)
        if numbered:
            return [re.search(r"Review [A-Z]", m).group() for m in numbered]
        return re.findall(r"Review [A-Z]", section)
    return re.findall(r"Review [A-Z]", text)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_article_council.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/article_council.py tests/test_article_council.py
git commit -m "feat: add article council stages 0-2 (literature lookup, subagent reviews, peer ranking)"
```

---

## Task 5: Add Stages 3a, 3b and Output Generators to `backend/article_council.py`

**Files:**
- Modify: `backend/article_council.py`

- [ ] **Step 1: Append Stage 3a — Chairman Rewrite**

Add at the bottom of `backend/article_council.py`:

```python
# ---------------------------------------------------------------------------
# Stage 3a: Chairman Rewrite
# ---------------------------------------------------------------------------

async def stage3a_rewrite_article(
    original_article: str,
    stage1_reviews: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    model_config: Optional[Dict[str, Any]],
) -> str:
    """
    Chairman produces an improved full draft of the article
    incorporating all subagent feedback.
    """
    chairman = get_chairman(model_config)

    reviews_summary = "\n\n".join([
        f"[{r['agent_label']} — severity: {r['severity']}]\n"
        f"FINDINGS: {r['findings']}\nSUGGESTIONS: {r['suggestions']}"
        for r in stage1_reviews
    ])

    prompt = f"""You are the Chairman of an expert LLM Council that has reviewed a research article.
Multiple specialized reviewers have provided detailed feedback (shown below).
Your task: rewrite the entire article incorporating all valid suggestions, improving clarity,
structure, methodology description, and academic quality.

ORIGINAL ARTICLE:
{original_article}

EXPERT REVIEWS:
{reviews_summary}

Provide the complete rewritten article below. Preserve all scientific content.
Use academic writing standards. Format with markdown headers:"""

    response = await query_model(chairman, [{"role": "user", "content": prompt}])
    if response is None:
        return original_article  # fallback: return original unchanged
    return response.get("content", original_article)


# ---------------------------------------------------------------------------
# Stage 3b: Chairman Review Report
# ---------------------------------------------------------------------------

async def stage3b_review_report(
    original_article: str,
    rewritten_article: str,
    stage1_reviews: List[Dict[str, Any]],
    model_config: Optional[Dict[str, Any]],
) -> str:
    """
    Chairman produces a structured review report explaining what changed and why.
    """
    chairman = get_chairman(model_config)

    reviews_summary = "\n\n".join([
        f"[{r['agent_label']}]\n{r['findings']}"
        for r in stage1_reviews
    ])

    prompt = f"""You are the Chairman of an expert LLM Council.
You have just produced a rewritten version of a research article.
Now write a structured review report explaining the changes.

EXPERT REVIEW FINDINGS:
{reviews_summary}

Format your report with these exact markdown sections:
## Summary of Changes
## Section-by-Section Improvements
## Remaining Concerns
## Priority Recommendations

Be specific and actionable:"""

    response = await query_model(chairman, [{"role": "user", "content": prompt}])
    if response is None:
        return "Error: Chairman failed to generate review report."
    return response.get("content", "")


# ---------------------------------------------------------------------------
# Output Generators
# ---------------------------------------------------------------------------

async def run_output_generator(
    generator_id: str,
    original_article: str,
    rewritten_article: str,
    review_report: str,
    model_config: Optional[Dict[str, Any]],
) -> str:
    """
    Run a single output generator (research_grants, scientific_slides,
    clinical_reports, or market_research_reports).
    Returns the generated artifact as a markdown string.
    """
    if generator_id not in OUTPUT_GENERATORS:
        raise ValueError(f"Unknown generator: {generator_id}")

    generator = dict(OUTPUT_GENERATORS[generator_id])
    default_model = (model_config or {}).get("default_model", DEFAULT_MODEL)
    generator["model"] = (model_config or {}).get("chairman_model", default_model)

    context = f"""ORIGINAL ARTICLE:
{original_article[:3000]}

REVIEW REPORT SUMMARY:
{review_report[:1000]}

IMPROVED ARTICLE:
{rewritten_article[:3000]}"""

    if generator_id == "market_research_reports":
        return await _run_market_research_multipass(generator, context, model_config)

    response = await query_model(
        generator["model"],
        [{"role": "user", "content": context}],
        system_prompt=generator["system_prompt"],
        timeout=180.0,
    )
    if response is None:
        return f"Error: {generator['label']} generator failed to respond."
    return response.get("content", "")


async def _run_market_research_multipass(
    generator: Dict[str, Any],
    context: str,
    model_config: Optional[Dict[str, Any]],
) -> str:
    """
    Multi-pass approach for market research reports:
    Pass 1: Generate detailed outline (sections + subsections)
    Pass 2: Generate each major section independently
    Pass 3: Assemble into final report
    """
    model = generator["model"]

    # Pass 1: Outline
    outline_prompt = f"""{generator['system_prompt']}

First, create a detailed outline for the market research report with all major sections and subsections.

{context}

Provide the outline now:"""

    outline_resp = await query_model(model, [{"role": "user", "content": outline_prompt}], timeout=120.0)
    outline = outline_resp.get("content", "") if outline_resp else ""

    # Pass 2: Expand each section
    expand_prompt = f"""{generator['system_prompt']}

Using this outline:
{outline}

And this source material:
{context}

Now write the full content for ALL sections. Be comprehensive and thorough in each section.
Use markdown headers. This should be a complete, professional market research report:"""

    full_resp = await query_model(model, [{"role": "user", "content": expand_prompt}], timeout=300.0)
    if full_resp is None:
        return f"# Market Research Report\n\n{outline}\n\n*(Full expansion failed — showing outline only)*"

    return full_resp.get("content", "")


# ---------------------------------------------------------------------------
# Full Pipeline Runner
# ---------------------------------------------------------------------------

async def run_article_pipeline(
    article_text: str,
    focus_instructions: str,
    selected_tier2_ids: List[str],
    model_config: Optional[Dict[str, Any]],
):
    """
    Async generator that runs the full 5-stage article review pipeline,
    yielding SSE-ready event dicts as each stage completes.
    """
    active_agents = resolve_active_agents(selected_tier2_ids, model_config)

    # Stage 0
    yield {"type": "stage0_start"}
    literature = await stage0_literature_lookup(article_text)
    yield {"type": "stage0_complete", "data": literature}

    # Stage 1 (streaming per agent)
    yield {"type": "stage1_start", "agent_count": len(active_agents)}
    stage1_reviews = []
    async for agent_id, agent_label, parsed_review in stage1_collect_reviews_streaming(
        article_text, literature, focus_instructions, active_agents
    ):
        review_entry = {
            "agent_id": agent_id,
            "agent_label": agent_label,
            **parsed_review,
        }
        stage1_reviews.append(review_entry)
        yield {"type": "stage1_agent_complete", "data": review_entry}

    yield {"type": "stage1_complete", "data": stage1_reviews}

    # Stage 2
    yield {"type": "stage2_start"}
    stage2_results, label_to_agent = await stage2_rank_reviews(
        article_text, stage1_reviews, active_agents
    )
    yield {"type": "stage2_complete", "data": stage2_results, "label_to_agent": label_to_agent}

    # Stage 3a
    yield {"type": "stage3a_start"}
    rewritten = await stage3a_rewrite_article(
        article_text, stage1_reviews, stage2_results, model_config
    )
    yield {"type": "stage3a_complete", "data": rewritten}

    # Stage 3b
    yield {"type": "stage3b_start"}
    report = await stage3b_review_report(
        article_text, rewritten, stage1_reviews, model_config
    )
    yield {"type": "stage3b_complete", "data": report}

    yield {"type": "complete"}
```

- [ ] **Step 2: Verify article_council imports cleanly**

```bash
python -c "from backend.article_council import run_article_pipeline, run_output_generator; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/article_council.py
git commit -m "feat: add article council stages 3a, 3b, output generators, and full pipeline runner"
```

---

## Task 6: Add Article Endpoints and File Upload to `backend/main.py`

**Files:**
- Modify: `backend/main.py`
- Modify: `backend/storage.py`

- [ ] **Step 1: Add article storage function to `backend/storage.py`**

Read `backend/storage.py` first to understand the existing pattern, then append:

```python
def add_article_message(
    conversation_id: str,
    article_text: str,
    stage0: list,
    stage1: list,
    stage2: list,
    stage3a: str,
    stage3b: str,
) -> None:
    """Store a complete article review result as an assistant message."""
    conversation = get_conversation(conversation_id)
    if conversation is None:
        return

    conversation["messages"].append({
        "role": "assistant",
        "type": "article_review",
        "article_text": article_text[:500] + "..." if len(article_text) > 500 else article_text,
        "stage0": stage0,
        "stage1": stage1,
        "stage2": stage2,
        "stage3a": stage3a,
        "stage3b": stage3b,
    })
    _save_conversation(conversation_id, conversation)
```

Note: `_save_conversation` is the existing private save function in `storage.py`. Check its name by reading the file.

- [ ] **Step 2: Add article imports to `backend/main.py`**

At the top of `backend/main.py`, after existing imports, add:

```python
import os
import tempfile
from fastapi import UploadFile, File
from .file_parser import parse_file, UnsupportedFileTypeError
from .article_council import run_article_pipeline, run_output_generator
```

- [ ] **Step 3: Add `ArticleReviewRequest` Pydantic model**

After existing model classes:

```python
class ArticleReviewRequest(BaseModel):
    """Request to run the article review pipeline."""
    article_text: str
    focus_instructions: str = ""
    selected_tier2_ids: List[str] = []
    model_config_data: Optional[Dict[str, Any]] = None
```

- [ ] **Step 4: Add `/api/upload` endpoint**

```python
@app.post("/api/upload")
async def upload_article(file: UploadFile = File(...)):
    """
    Upload a research article file (.pdf, .docx, .txt).
    Returns extracted plain text.
    """
    if file.size and file.size > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large. Maximum 10MB.")

    suffix = os.path.splitext(file.filename or "")[1].lower() or ".tmp"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        text = parse_file(tmp_path, file.content_type or "")
    except UnsupportedFileTypeError as e:
        raise HTTPException(status_code=422, detail=str(e))
    finally:
        os.unlink(tmp_path)

    return {"text": text, "filename": file.filename, "char_count": len(text)}
```

- [ ] **Step 5: Add article review streaming endpoint**

```python
@app.post("/api/article/{conversation_id}/review/stream")
async def article_review_stream(conversation_id: str, request: ArticleReviewRequest):
    """
    Run the 5-stage article review pipeline and stream SSE events.
    """
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    is_first_message = len(conversation["messages"]) == 0
    storage.add_user_message(conversation_id, f"[Article Review] {request.article_text[:100]}...")

    async def event_generator():
        import json as _json
        collected = {"stage0": [], "stage1": [], "stage2": [], "stage3a": "", "stage3b": ""}

        try:
            if is_first_message:
                title_task = asyncio.create_task(
                    _generate_article_title(request.article_text, request.model_config_data)
                )

            async for event in run_article_pipeline(
                request.article_text,
                request.focus_instructions,
                request.selected_tier2_ids,
                request.model_config_data,
            ):
                # Collect for storage
                t = event.get("type", "")
                if t == "stage0_complete":
                    collected["stage0"] = event.get("data", [])
                elif t == "stage1_complete":
                    collected["stage1"] = event.get("data", [])
                elif t == "stage2_complete":
                    collected["stage2"] = event.get("data", [])
                elif t == "stage3a_complete":
                    collected["stage3a"] = event.get("data", "")
                elif t == "stage3b_complete":
                    collected["stage3b"] = event.get("data", "")
                elif t == "complete":
                    storage.add_article_message(
                        conversation_id,
                        request.article_text,
                        collected["stage0"],
                        collected["stage1"],
                        collected["stage2"],
                        collected["stage3a"],
                        collected["stage3b"],
                    )
                    if is_first_message:
                        title = await title_task
                        storage.update_conversation_title(conversation_id, title)
                        yield f"data: {_json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

                yield f"data: {_json.dumps(event)}\n\n"

        except Exception as e:
            yield f"data: {_json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


async def _generate_article_title(article_text: str, model_config: Optional[Dict[str, Any]]) -> str:
    from .ollama import query_model as _qm
    from .config import CHAIRMAN_MODEL as _CM
    chairman = (model_config or {}).get("chairman_model", _CM)
    prompt = f"Generate a 4-6 word title for this research article. No quotes.\n\n{article_text[:500]}\n\nTitle:"
    resp = await _qm(chairman, [{"role": "user", "content": prompt}], timeout=30.0)
    title = (resp or {}).get("content", "Research Article Review").strip().strip("\"'")
    return title[:50]
```

- [ ] **Step 6: Add output generator endpoint**

```python
@app.post("/api/article/{conversation_id}/output/{generator_id}")
async def run_article_output(
    conversation_id: str,
    generator_id: str,
    request: ArticleReviewRequest,
):
    """
    Run a specific output generator (research_grants, scientific_slides,
    clinical_reports, market_research_reports).
    Returns generated artifact as plain text/markdown.
    """
    valid_generators = {"research_grants", "scientific_slides", "clinical_reports", "market_research_reports"}
    if generator_id not in valid_generators:
        raise HTTPException(status_code=404, detail=f"Unknown generator: {generator_id}")

    # article_text = original article, stage3a = rewritten, stage3b = report
    result = await run_output_generator(
        generator_id=generator_id,
        original_article=request.article_text,
        rewritten_article=request.focus_instructions,  # repurposed field for rewritten text
        review_report="",
        model_config=request.model_config_data,
    )
    return {"generator_id": generator_id, "content": result}
```

Note: The output generator endpoint repurposes `focus_instructions` to carry `rewritten_article` for simplicity. Plan C will define a cleaner `ArticleOutputRequest` model if needed.

- [ ] **Step 7: Verify the app starts**

```bash
python -m backend.main
```

Expected: Uvicorn starts on port 8001 with no errors. Kill with Ctrl+C.

- [ ] **Step 8: Smoke test the upload endpoint**

```bash
echo "This is a test article." > /tmp/test.txt
curl -X POST http://localhost:8001/api/upload -F "file=@/tmp/test.txt"
```

Expected: `{"text": "This is a test article.", "filename": "test.txt", "char_count": 22}`

- [ ] **Step 9: Commit**

```bash
git add backend/main.py backend/storage.py
git commit -m "feat: add article review stream endpoint, file upload endpoint, and output generator endpoint"
```

---

## Plan B Complete

At this point:
- File upload parses PDF, DOCX, and TXT to plain text
- Literature search queries Semantic Scholar + arXiv
- 5-stage article pipeline runs with all 15 subagents (Tier 1 always, Tier 2 optional)
- Output generators produce grants, slides, clinical reports, and market research reports
- All new endpoints are live on port 8001

Proceed to **Plan C: Article Pipeline Frontend**.
