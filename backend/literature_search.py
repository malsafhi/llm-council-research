"""Literature search using Semantic Scholar and arXiv free APIs."""

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from typing import List, Dict, Any

import httpx

logger = logging.getLogger(__name__)

SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
ARXIV_URL = "http://export.arxiv.org/api/query"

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
    """Extract top N significant words from text for search queries."""
    words = re.findall(r"[a-zA-Z]{4,}", text.lower())
    filtered = [w for w in words if w not in _STOP_WORDS]
    freq: Dict[str, int] = {}
    for w in filtered:
        freq[w] = freq.get(w, 0) + 1
    sorted_words = sorted(freq.keys(), key=lambda w: freq[w], reverse=True)
    return sorted_words[:max_keywords]


async def search_semantic_scholar(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Search Semantic Scholar. Returns list of paper dicts."""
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
        logger.error("Semantic Scholar search error: %s", e)
        return []


async def search_arxiv(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Search arXiv. Returns list of paper dicts."""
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
        logger.error("arXiv search error: %s", e)
        return []


def deduplicate_papers(papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove near-duplicate papers by normalized title."""
    seen: set = set()
    unique = []
    for paper in papers:
        normalized = re.sub(r"\s+", " ", paper["title"].lower().strip())
        if normalized not in seen:
            seen.add(normalized)
            unique.append(paper)
    return unique


async def search_literature(article_text: str) -> List[Dict[str, Any]]:
    """Main entry: search both sources, deduplicate, return up to 10 papers."""
    keywords = extract_keywords(article_text[:1000])
    query = " ".join(keywords[:4])

    s2_results, arxiv_results = await asyncio.gather(
        search_semantic_scholar(query, max_results=5),
        search_arxiv(query, max_results=5),
    )

    combined = s2_results + arxiv_results
    return deduplicate_papers(combined)[:10]
