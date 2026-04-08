import pytest
from unittest.mock import AsyncMock, patch, MagicMock

@pytest.mark.asyncio
async def test_query_model_returns_content():
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "message": {"content": "Hello from Ollama"}
    }
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        from backend.ollama import query_model
        result = await query_model("llama3.2", [{"role": "user", "content": "hi"}])

    assert result == {"content": "Hello from Ollama"}


@pytest.mark.asyncio
async def test_query_model_with_system_prompt_prepends_system_message():
    captured_payload = {}

    mock_response = MagicMock()
    mock_response.json.return_value = {"message": {"content": "ok"}}
    mock_response.raise_for_status = MagicMock()

    async def capture_post(url, json):
        captured_payload.update(json)
        return mock_response

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = capture_post
        mock_client_class.return_value = mock_client

        from backend.ollama import query_model
        await query_model("llama3.2", [{"role": "user", "content": "hi"}], system_prompt="You are helpful")

    assert captured_payload["messages"][0] == {"role": "system", "content": "You are helpful"}
    assert captured_payload["messages"][1] == {"role": "user", "content": "hi"}


@pytest.mark.asyncio
async def test_query_model_returns_none_on_error():
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=Exception("connection refused"))
        mock_client_class.return_value = mock_client

        from backend.ollama import query_model
        result = await query_model("llama3.2", [{"role": "user", "content": "hi"}])

    assert result is None


@pytest.mark.asyncio
async def test_list_models_returns_model_names():
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "models": [{"name": "llama3.2"}, {"name": "mistral"}]
    }
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        from backend.ollama import list_models
        result = await list_models()

    assert result == ["llama3.2", "mistral"]


@pytest.mark.asyncio
async def test_query_agents_parallel_returns_keyed_by_agent_id():
    mock_response = MagicMock()
    mock_response.json.return_value = {"message": {"content": "response"}}
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        from backend.ollama import query_agents_parallel
        agents = [
            {"id": "agent_a", "model": "llama3.2", "system_prompt": None},
            {"id": "agent_b", "model": "mistral", "system_prompt": None},
        ]
        result = await query_agents_parallel(agents, [{"role": "user", "content": "hi"}])

    assert "agent_a" in result
    assert "agent_b" in result
    assert result["agent_a"] == {"content": "response"}
    assert result["agent_b"] == {"content": "response"}


@pytest.mark.asyncio
async def test_query_agents_streaming_yields_all_agents():
    mock_response = MagicMock()
    mock_response.json.return_value = {"message": {"content": "streamed"}}
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        from backend.ollama import query_agents_streaming
        agents = [
            {"id": "reviewer_1", "label": "Language Editor", "model": "llama3.2", "system_prompt": "You review language."},
            {"id": "reviewer_2", "label": "Structure Critic", "model": "llama3.2", "system_prompt": "You review structure."},
        ]
        results = []
        async for agent_id, agent_label, response in query_agents_streaming(
            agents, [{"role": "user", "content": "review this"}]
        ):
            results.append((agent_id, agent_label, response))

    assert len(results) == 2
    agent_ids = {r[0] for r in results}
    assert "reviewer_1" in agent_ids
    assert "reviewer_2" in agent_ids
    for _, _, response in results:
        assert response == {"content": "streamed"}
