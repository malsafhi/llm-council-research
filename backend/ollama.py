"""Ollama API client for local LLM inference."""

import asyncio
import logging
import httpx
from typing import List, Dict, Any, Optional

from .config import OLLAMA_BASE_URL

logger = logging.getLogger(__name__)


async def query_model(
    model: str,
    messages: List[Dict[str, str]],
    system_prompt: Optional[str] = None,
    timeout: float = 120.0,
) -> Optional[Dict[str, Any]]:
    """Query a single Ollama model. Returns {'content': str} or None on failure."""
    full_messages: List[Dict[str, str]] = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    payload = {"model": model, "messages": full_messages, "stream": False}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return {"content": data["message"]["content"]}
    except Exception as e:
        logger.error("Error querying Ollama model %s: %s", model, e)
        return None


async def query_agents_parallel(
    agents: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
) -> Dict[str, Optional[Dict[str, Any]]]:
    """
    Query multiple agents in parallel.
    Each agent dict must have: id (str), model (str), system_prompt (str|None).
    Returns {agent_id: response_or_none}.
    """
    tasks = [
        query_model(agent["model"], messages, agent.get("system_prompt"))
        for agent in agents
    ]
    responses = await asyncio.gather(*tasks)
    return {agent["id"]: resp for agent, resp in zip(agents, responses)}


async def query_agents_streaming(
    agents: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
):
    """
    Query multiple agents, yielding (agent_id, agent_label, response) as each completes.
    Uses asyncio.as_completed so results stream in arrival order.
    """
    async def _run(agent: Dict[str, Any]):
        result = await query_model(agent["model"], messages, agent.get("system_prompt"))
        return agent["id"], agent.get("label", agent["id"]), result

    tasks = [asyncio.create_task(_run(agent)) for agent in agents]
    for coro in asyncio.as_completed(tasks):
        agent_id, agent_label, result = await coro
        yield agent_id, agent_label, result


async def list_models() -> List[str]:
    """Return names of all locally available Ollama models."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            data = response.json()
            return [m["name"] for m in data.get("models", [])]
    except Exception as e:
        logger.error("Error listing Ollama models: %s", e)
        return []
