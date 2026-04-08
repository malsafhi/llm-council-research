# tests/test_article_council.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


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


@pytest.mark.asyncio
async def test_stage1_skips_none_responses():
    from backend.article_council import stage1_collect_reviews_streaming

    agents = [{"id": "lang", "label": "Language Editor", "model": "llama3.2", "system_prompt": ""}]

    with patch("backend.article_council.query_agents_streaming") as mock_stream:
        async def _gen(agents, messages):
            yield "lang", "Language Editor", None  # simulate failure
            yield "lang", "Language Editor", {"content": "FINDINGS:\n- X\nSEVERITY: low\nSUGGESTIONS:\n- Y"}
        mock_stream.return_value = _gen(agents, [])

        results = []
        async for agent_id, label, parsed in stage1_collect_reviews_streaming(
            "article text", [], "", agents
        ):
            results.append((agent_id, parsed))

    assert len(results) == 1  # None was skipped
    assert results[0][0] == "lang"


@pytest.mark.asyncio
async def test_stage2_returns_rankings():
    from backend.article_council import stage2_rank_reviews

    agents = [{"id": "lang", "label": "Language Editor", "model": "llama3.2", "system_prompt": ""}]
    stage1_reviews = [{"agent_id": "lang", "agent_label": "Language Editor", "raw": "FINDINGS:\n- X\nSEVERITY: low\nSUGGESTIONS:\n- Y", "findings": "X", "severity": "low", "suggestions": "Y"}]

    with patch("backend.article_council.query_agents_parallel") as mock_parallel:
        mock_parallel.return_value = {"lang": {"content": "FINAL RANKING:\n1. Review A"}}

        results, label_map = await stage2_rank_reviews("article text", stage1_reviews, agents)

    assert len(results) == 1
    assert results[0]["agent_id"] == "lang"
    assert "Review A" in results[0]["parsed_ranking"]
    assert "Review A" in label_map


def test_parse_agent_review_handles_trailing_newline():
    from backend.article_council import parse_agent_review
    raw = "FINDINGS:\n- Issue A\nSEVERITY: high\nSUGGESTIONS:\n- Fix A\n"
    result = parse_agent_review(raw)
    assert "Fix A" in result["suggestions"]
