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
