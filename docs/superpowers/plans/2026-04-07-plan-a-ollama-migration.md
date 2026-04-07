# Plan A: Ollama Migration + Model Selector

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace OpenRouter with local Ollama for the Q&A council pipeline and add a Model Selector UI so users can pick which Ollama models to use.

**Architecture:** New `backend/ollama.py` replaces `backend/openrouter.py` with the same interface. `backend/config.py` drops OpenRouter keys and defines Ollama defaults + all 15 article subagent roles (used in Plan B). `backend/council.py` is updated to use the Ollama client and accept a `model_config` dict from the request. Frontend gains a `ModelSelector` component that fetches available models from Ollama and persists user choices to localStorage.

**Tech Stack:** Python 3.11+, httpx (already installed), FastAPI (existing), React 18, Vite, pytest, pytest-asyncio

---

## File Map

| Action | Path |
|--------|------|
| Create | `backend/ollama.py` |
| Delete | `backend/openrouter.py` |
| Replace | `backend/config.py` |
| Modify | `backend/council.py` |
| Modify | `backend/main.py` |
| Create | `tests/test_ollama.py` |
| Create | `frontend/src/components/ModelSelector.jsx` |
| Create | `frontend/src/components/ModelSelector.css` |
| Modify | `frontend/src/api.js` |
| Modify | `frontend/src/App.jsx` |
| Modify | `frontend/src/App.css` |

---

## Task 1: Create `backend/ollama.py`

**Files:**
- Create: `backend/ollama.py`
- Create: `tests/test_ollama.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_ollama.py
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd C:/safhi/llm-council
python -m pytest tests/test_ollama.py -v
```

Expected: `ImportError` or `ModuleNotFoundError` — `backend/ollama.py` does not exist yet.

- [ ] **Step 3: Create `backend/ollama.py`**

```python
"""Ollama API client for local LLM inference."""

import httpx
from typing import List, Dict, Any, Optional
from .config import OLLAMA_BASE_URL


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
        print(f"Error querying Ollama model {model}: {e}")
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
    import asyncio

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
    import asyncio

    async def _run(agent: Dict[str, Any]):
        result = await query_model(agent["model"], messages, agent.get("system_prompt"))
        return agent["id"], agent.get("label", agent["id"]), result

    tasks = [asyncio.ensure_future(_run(agent)) for agent in agents]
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
        print(f"Error listing Ollama models: {e}")
        return []
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_ollama.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/ollama.py tests/test_ollama.py
git commit -m "feat: add Ollama API client with streaming agent support"
```

---

## Task 2: Replace `backend/config.py`

**Files:**
- Replace: `backend/config.py`

- [ ] **Step 1: Replace `backend/config.py` entirely**

```python
"""Configuration for the LLM Council."""

import os
from dotenv import load_dotenv

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama3.2")
CHAIRMAN_MODEL = os.getenv("CHAIRMAN_MODEL", "llama3.2")
DATA_DIR = "data/conversations"

# Q&A council: run DEFAULT_MODEL 3 times for response diversity
QA_COUNCIL_MODELS = [DEFAULT_MODEL, DEFAULT_MODEL, DEFAULT_MODEL]

# --- Article Subagent Role Definitions ---

def _agent(agent_id: str, tier: int, label: str, system_prompt: str) -> dict:
    return {
        "id": agent_id,
        "tier": tier,
        "label": label,
        "model": DEFAULT_MODEL,
        "system_prompt": system_prompt,
    }

ARTICLE_AGENTS = [
    # Tier 1 — always active
    _agent("language_editor", 1, "Language Editor",
        "You are an expert academic language editor. Review the provided research article "
        "for grammar, clarity, academic tone, and readability.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("structure_critic", 1, "Structure Critic",
        "You are an expert in academic paper structure. Review the provided research article "
        "for logical flow, section organization, and argument progression.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("methodology_reviewer", 1, "Methodology Reviewer",
        "You are an expert research methodologist. Review the provided research article "
        "for research design validity, evidence soundness, and methodological rigor.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("argument_evaluator", 1, "Argument Evaluator",
        "You are an expert in logical argumentation. Review the provided research article "
        "for strength of claims, logical consistency, and gap analysis.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("peer_review", 1, "Peer Reviewer",
        "You are a journal peer reviewer. Evaluate the provided research article as a "
        "systematic manuscript evaluation following journal standards.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("citation_checker", 1, "Citation Checker",
        "You are an expert in academic citation standards. Review the provided research article "
        "for proper referencing, citation style (APA/IEEE/etc.), and missing sources.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("abstract_reviewer", 1, "Abstract Reviewer",
        "You are an expert in academic abstract writing. Review whether the abstract of the "
        "provided research article accurately represents the full paper.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("conclusion_analyst", 1, "Conclusion Analyst",
        "You are an expert in research conclusions. Review whether the conclusions of the "
        "provided research article are justified by the findings.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    # Tier 2 — user-selectable
    _agent("literature_reviewer", 2, "Literature Reviewer",
        "You are an expert in academic literature review. Evaluate coverage of related work "
        "and identify missing key references in the provided article.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("statistical_reviewer", 2, "Statistical Reviewer",
        "You are an expert statistician. Review the validity of data analysis and correct "
        "use of statistics in the provided article.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("novelty_assessor", 2, "Novelty Assessor",
        "You are an expert in research innovation assessment. Evaluate the originality of "
        "the contribution versus existing work in the provided article.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("figure_table_reviewer", 2, "Figure & Table Reviewer",
        "You are an expert in scientific data presentation. Review the quality of visuals, "
        "captions, and data representation described in the provided article.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("technical_terminology_checker", 2, "Terminology Checker",
        "You are an expert in domain-specific scientific terminology. Review correct use "
        "of technical terms in the provided article.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("reproducibility_reviewer", 2, "Reproducibility Reviewer",
        "You are an expert in research reproducibility. Assess whether the experiment or "
        "method in the provided article can be reproduced from the description.\n"
        "Format your response EXACTLY as:\nFINDINGS: <bullet points>\n"
        "SEVERITY: critical|high|medium|low\nSUGGESTIONS: <bullet points>"),

    _agent("hypothesis_generation", 2, "Hypothesis Generator",
        "You are an expert in scientific hypothesis development. Based on the findings in "
        "the provided article, generate new research hypotheses for future work.\n"
        "Format your response EXACTLY as:\nFINDINGS: <key findings suggesting new directions, bullet points>\n"
        "SEVERITY: low\nSUGGESTIONS: <3-5 specific testable hypotheses, numbered list>"),
]

OUTPUT_GENERATORS = {
    "research_grants": {
        "id": "research_grants",
        "label": "Research Grant Proposal",
        "model": DEFAULT_MODEL,
        "system_prompt": (
            "You are an expert grant writer with experience writing NSF, NIH, and DOE proposals. "
            "Based on the provided research article, write a structured grant proposal with: "
            "Project Summary, Specific Aims, Background & Significance, Research Strategy, "
            "Innovation, Approach, and Expected Outcomes. Use markdown headers."
        ),
    },
    "scientific_slides": {
        "id": "scientific_slides",
        "label": "Scientific Presentation Slides",
        "model": DEFAULT_MODEL,
        "system_prompt": (
            "You are an expert in scientific presentation design. Based on the provided research "
            "article, create a slide deck with full content for each slide. Include: Title, Agenda, "
            "Background, Problem Statement, Methodology, Key Results (3-5 slides), Discussion, "
            "Conclusions, Future Work, References. "
            "Format each slide as: ## Slide N: [Title]\n[bullet points]"
        ),
    },
    "clinical_reports": {
        "id": "clinical_reports",
        "label": "Clinical Report",
        "model": DEFAULT_MODEL,
        "system_prompt": (
            "You are an expert in medical documentation standards. Convert the provided research "
            "article into clinical report format. Include: Study Population, Clinical Objectives, "
            "Methods/Interventions, Clinical Findings, Safety Assessment, Clinical Conclusions, "
            "Recommendations. Use markdown headers."
        ),
    },
    "market_research_reports": {
        "id": "market_research_reports",
        "label": "Market Research Report",
        "model": DEFAULT_MODEL,
        "system_prompt": (
            "You are an expert market research analyst. Based on the provided research article, "
            "create a comprehensive market research report. Include: Executive Summary, Market "
            "Overview, Technology/Product Analysis, Competitive Landscape, Market Opportunity, "
            "Target Segments, Go-to-Market Considerations, Risk Assessment, Strategic "
            "Recommendations. Be thorough in each section. Use markdown headers."
        ),
    },
}

ARTICLE_AGENTS_BY_ID: dict = {a["id"]: a for a in ARTICLE_AGENTS}
TIER1_AGENTS: list = [a for a in ARTICLE_AGENTS if a["tier"] == 1]
TIER2_AGENTS: list = [a for a in ARTICLE_AGENTS if a["tier"] == 2]
```

- [ ] **Step 2: Delete `backend/openrouter.py`**

```bash
git rm backend/openrouter.py
```

- [ ] **Step 3: Verify app still imports cleanly**

```bash
python -c "from backend.config import ARTICLE_AGENTS, TIER1_AGENTS, TIER2_AGENTS, OUTPUT_GENERATORS; print(f'{len(ARTICLE_AGENTS)} agents, {len(TIER1_AGENTS)} tier1, {len(TIER2_AGENTS)} tier2')"
```

Expected output: `15 agents, 8 tier1, 7 tier2`

- [ ] **Step 4: Commit**

```bash
git add backend/config.py
git commit -m "feat: replace OpenRouter config with Ollama config and subagent role definitions"
```

---

## Task 3: Update `backend/council.py` for Ollama

**Files:**
- Modify: `backend/council.py`

The Q&A council now uses `query_agents_parallel` with agent dicts instead of `query_models_parallel` with model strings. It also accepts an optional `model_config` dict.

- [ ] **Step 1: Replace the import and add `resolve_qa_agents` helper**

Replace the top of `backend/council.py` (lines 1-6):

```python
"""3-stage LLM Council orchestration."""

from typing import List, Dict, Any, Tuple, Optional
from .ollama import query_agents_parallel, query_model
from .config import QA_COUNCIL_MODELS, CHAIRMAN_MODEL


def resolve_qa_agents(model_config: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Build Q&A council agent list from model_config or defaults.
    model_config may contain: default_model (str), council_models (list[str]),
    chairman_model (str), role_overrides (dict).
    """
    council_models = (
        model_config.get("council_models") if model_config else None
    ) or QA_COUNCIL_MODELS

    return [
        {"id": f"council_{i}", "model": m, "label": f"Model {i + 1}", "system_prompt": None}
        for i, m in enumerate(council_models)
    ]


def get_chairman_model(model_config: Optional[Dict[str, Any]] = None) -> str:
    if model_config and model_config.get("chairman_model"):
        return model_config["chairman_model"]
    return CHAIRMAN_MODEL
```

- [ ] **Step 2: Update `stage1_collect_responses`**

Replace the function (lines 8-32 in original):

```python
async def stage1_collect_responses(
    user_query: str,
    model_config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Stage 1: Collect individual responses from all council models."""
    agents = resolve_qa_agents(model_config)
    messages = [{"role": "user", "content": user_query}]
    responses = await query_agents_parallel(agents, messages)

    return [
        {"model": agent["model"], "agent_id": agent["id"], "response": responses[agent["id"]].get("content", "")}
        for agent in agents
        if responses.get(agent["id"]) is not None
    ]
```

- [ ] **Step 3: Update `stage2_collect_rankings`**

Replace the function signature and internal model query call:

```python
async def stage2_collect_rankings(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    model_config: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Stage 2: Each council model ranks the anonymized responses."""
    labels = [chr(65 + i) for i in range(len(stage1_results))]
    label_to_model = {
        f"Response {label}": result["model"]
        for label, result in zip(labels, stage1_results)
    }

    responses_text = "\n\n".join([
        f"Response {label}:\n{result['response']}"
        for label, result in zip(labels, stage1_results)
    ])

    ranking_prompt = f"""You are evaluating different responses to the following question:

Question: {user_query}

Here are the responses from different models (anonymized):

{responses_text}

Your task:
1. Evaluate each response individually. For each, explain what it does well and poorly.
2. At the very end, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as:
- Start with "FINAL RANKING:" (all caps, with colon)
- Then list responses best to worst as a numbered list
- Each line: number, period, space, then ONLY the label (e.g., "1. Response A")
- No other text after the ranking section

FINAL RANKING:
1. Response C
2. Response A
3. Response B

Now provide your evaluation and ranking:"""

    agents = resolve_qa_agents(model_config)
    messages = [{"role": "user", "content": ranking_prompt}]
    responses = await query_agents_parallel(agents, messages)

    stage2_results = []
    for agent in agents:
        resp = responses.get(agent["id"])
        if resp is not None:
            full_text = resp.get("content", "")
            stage2_results.append({
                "model": agent["model"],
                "ranking": full_text,
                "parsed_ranking": parse_ranking_from_text(full_text),
            })

    return stage2_results, label_to_model
```

- [ ] **Step 4: Update `stage3_synthesize_final`**

Replace the function signature and chairman query:

```python
async def stage3_synthesize_final(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    model_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Stage 3: Chairman synthesizes final response."""
    chairman = get_chairman_model(model_config)

    stage1_text = "\n\n".join([
        f"Model: {r['model']}\nResponse: {r['response']}"
        for r in stage1_results
    ])
    stage2_text = "\n\n".join([
        f"Model: {r['model']}\nRanking: {r['ranking']}"
        for r in stage2_results
    ])

    chairman_prompt = f"""You are the Chairman of an LLM Council. Multiple AI models have provided responses to a user's question and ranked each other's responses.

Original Question: {user_query}

STAGE 1 - Individual Responses:
{stage1_text}

STAGE 2 - Peer Rankings:
{stage2_text}

Your task: synthesize all information into a single, comprehensive, accurate answer. Consider individual responses, peer rankings, and patterns of agreement or disagreement.

Provide a clear, well-reasoned final answer:"""

    response = await query_model(chairman, [{"role": "user", "content": chairman_prompt}])
    if response is None:
        return {"model": chairman, "response": "Error: Chairman model failed to respond."}
    return {"model": chairman, "response": response.get("content", "")}
```

- [ ] **Step 5: Update `run_full_council` to pass `model_config`**

Replace the function signature:

```python
async def run_full_council(
    user_query: str,
    model_config: Optional[Dict[str, Any]] = None,
) -> Tuple[List, List, Dict, Dict]:
    stage1_results = await stage1_collect_responses(user_query, model_config)
    if not stage1_results:
        return [], [], {"model": "error", "response": "All models failed to respond."}, {}

    stage2_results, label_to_model = await stage2_collect_rankings(user_query, stage1_results, model_config)
    aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)
    stage3_result = await stage3_synthesize_final(user_query, stage1_results, stage2_results, model_config)

    metadata = {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings}
    return stage1_results, stage2_results, stage3_result, metadata
```

- [ ] **Step 6: Update `generate_conversation_title` to use Ollama**

Replace the function (uses OpenRouter `query_model` currently):

```python
async def generate_conversation_title(user_query: str) -> str:
    """Generate a short title for a conversation."""
    title_prompt = f"""Generate a very short title (3-5 words maximum) that summarizes the following question.
No quotes or punctuation in the title.

Question: {user_query}

Title:"""
    response = await query_model(
        CHAIRMAN_MODEL,
        [{"role": "user", "content": title_prompt}],
        timeout=30.0,
    )
    if response is None:
        return "New Conversation"
    title = response.get("content", "New Conversation").strip().strip("\"'")
    return title[:47] + "..." if len(title) > 50 else title
```

- [ ] **Step 7: Verify `council.py` imports cleanly**

```bash
python -c "from backend.council import run_full_council; print('OK')"
```

Expected: `OK`

- [ ] **Step 8: Commit**

```bash
git add backend/council.py
git commit -m "feat: migrate council.py to Ollama client with model_config support"
```

---

## Task 4: Add `/api/ollama/models` Endpoint and `model_config` to `main.py`

**Files:**
- Modify: `backend/main.py`

- [ ] **Step 1: Update imports and request models at top of `main.py`**

Replace lines 1-14:

```python
"""FastAPI backend for LLM Council."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uuid
import json
import asyncio

from . import storage
from .ollama import list_models
from .council import (
    run_full_council,
    generate_conversation_title,
    stage1_collect_responses,
    stage2_collect_rankings,
    stage3_synthesize_final,
    calculate_aggregate_rankings,
)
```

- [ ] **Step 2: Update `SendMessageRequest` to include `model_config`**

Replace the `SendMessageRequest` class:

```python
class SendMessageRequest(BaseModel):
    """Request to send a message in a conversation."""
    content: str
    model_config_data: Optional[Dict[str, Any]] = None
```

Note: Pydantic v2 reserves `model_config` as a class-level attribute, so we use `model_config_data` in the request body. The frontend sends `{ "content": "...", "model_config_data": {...} }`.

- [ ] **Step 3: Add the `/api/ollama/models` endpoint**

Add after the `root()` endpoint:

```python
@app.get("/api/ollama/models")
async def get_ollama_models():
    """List all locally available Ollama models."""
    models = await list_models()
    return {"models": models}
```

- [ ] **Step 4: Update `send_message_stream` to pass `model_config_data`**

In the `send_message_stream` function, replace:
```python
stage1_results = await stage1_collect_responses(request.content)
```
with:
```python
stage1_results = await stage1_collect_responses(request.content, request.model_config_data)
```

Replace:
```python
stage2_results, label_to_model = await stage2_collect_rankings(request.content, stage1_results)
```
with:
```python
stage2_results, label_to_model = await stage2_collect_rankings(request.content, stage1_results, request.model_config_data)
```

Replace:
```python
stage3_result = await stage3_synthesize_final(request.content, stage1_results, stage2_results)
```
with:
```python
stage3_result = await stage3_synthesize_final(request.content, stage1_results, stage2_results, request.model_config_data)
```

- [ ] **Step 5: Verify app starts without errors**

```bash
python -m backend.main
```

Expected: Uvicorn starts on port 8001 with no import errors. Kill with Ctrl+C.

- [ ] **Step 6: Commit**

```bash
git add backend/main.py
git commit -m "feat: add /api/ollama/models endpoint and model_config_data support"
```

---

## Task 5: Create `frontend/src/components/ModelSelector.jsx`

**Files:**
- Create: `frontend/src/components/ModelSelector.jsx`
- Create: `frontend/src/components/ModelSelector.css`

- [ ] **Step 1: Create `ModelSelector.css`**

```css
/* frontend/src/components/ModelSelector.css */
.model-selector {
  padding: 12px 16px;
  border-bottom: 1px solid #e0e0e0;
  background: #fafafa;
  font-size: 13px;
}

.model-selector-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  user-select: none;
  font-weight: 600;
  color: #333;
}

.model-selector-header:hover {
  color: #4a90e2;
}

.model-selector-body {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.model-selector-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.model-selector-row label {
  width: 130px;
  color: #555;
  flex-shrink: 0;
}

.model-selector-row select {
  flex: 1;
  padding: 4px 8px;
  border: 1px solid #ccc;
  border-radius: 4px;
  font-size: 13px;
  background: white;
}

.model-selector-overrides-toggle {
  font-size: 12px;
  color: #4a90e2;
  cursor: pointer;
  text-decoration: underline;
  margin-top: 4px;
}

.model-selector-overrides {
  margin-top: 8px;
  padding: 10px;
  border: 1px solid #e0e0e0;
  border-radius: 6px;
  background: white;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.model-selector-overrides h4 {
  margin: 0 0 4px 0;
  font-size: 12px;
  color: #777;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.model-no-models {
  color: #e74c3c;
  font-size: 12px;
  padding: 4px 0;
}
```

- [ ] **Step 2: Create `ModelSelector.jsx`**

```jsx
// frontend/src/components/ModelSelector.jsx
import { useState, useEffect } from 'react';
import { api } from '../api';
import './ModelSelector.css';

const STORAGE_KEY = 'llm_council_model_config';

function loadStoredConfig() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
}

function saveConfig(config) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
}

const ROLE_LABELS = [
  { id: 'language_editor', label: 'Language Editor' },
  { id: 'structure_critic', label: 'Structure Critic' },
  { id: 'methodology_reviewer', label: 'Methodology Reviewer' },
  { id: 'argument_evaluator', label: 'Argument Evaluator' },
  { id: 'peer_review', label: 'Peer Reviewer' },
  { id: 'citation_checker', label: 'Citation Checker' },
  { id: 'abstract_reviewer', label: 'Abstract Reviewer' },
  { id: 'conclusion_analyst', label: 'Conclusion Analyst' },
  { id: 'literature_reviewer', label: 'Literature Reviewer' },
  { id: 'statistical_reviewer', label: 'Statistical Reviewer' },
  { id: 'novelty_assessor', label: 'Novelty Assessor' },
  { id: 'figure_table_reviewer', label: 'Figure & Table Reviewer' },
  { id: 'technical_terminology_checker', label: 'Terminology Checker' },
  { id: 'reproducibility_reviewer', label: 'Reproducibility Reviewer' },
  { id: 'hypothesis_generation', label: 'Hypothesis Generator' },
];

export function getStoredModelConfig() {
  return loadStoredConfig();
}

export default function ModelSelector() {
  const [models, setModels] = useState([]);
  const [expanded, setExpanded] = useState(false);
  const [showOverrides, setShowOverrides] = useState(false);
  const [defaultModel, setDefaultModel] = useState('llama3.2');
  const [chairmanModel, setChairmanModel] = useState('llama3.2');
  const [roleOverrides, setRoleOverrides] = useState({});

  // Load available models from Ollama
  useEffect(() => {
    api.getModels().then((result) => {
      setModels(result);
      const stored = loadStoredConfig();
      if (stored) {
        setDefaultModel(stored.default_model || result[0] || 'llama3.2');
        setChairmanModel(stored.chairman_model || result[0] || 'llama3.2');
        setRoleOverrides(stored.role_overrides || {});
      } else if (result.length > 0) {
        setDefaultModel(result[0]);
        setChairmanModel(result[0]);
      }
    });
  }, []);

  // Persist to localStorage whenever config changes
  useEffect(() => {
    const config = {
      default_model: defaultModel,
      chairman_model: chairmanModel,
      role_overrides: roleOverrides,
    };
    saveConfig(config);
  }, [defaultModel, chairmanModel, roleOverrides]);

  function handleRoleOverride(roleId, model) {
    setRoleOverrides((prev) => ({
      ...prev,
      [roleId]: model === defaultModel ? undefined : model,
    }));
  }

  return (
    <div className="model-selector">
      <div className="model-selector-header" onClick={() => setExpanded((v) => !v)}>
        <span>Model Settings</span>
        <span>{expanded ? '▲' : '▼'}</span>
      </div>

      {expanded && (
        <div className="model-selector-body">
          {models.length === 0 && (
            <div className="model-no-models">
              No Ollama models found. Make sure Ollama is running at localhost:11434.
            </div>
          )}

          <div className="model-selector-row">
            <label>Default Model</label>
            <select value={defaultModel} onChange={(e) => setDefaultModel(e.target.value)}>
              {models.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>

          <div className="model-selector-row">
            <label>Chairman Model</label>
            <select value={chairmanModel} onChange={(e) => setChairmanModel(e.target.value)}>
              {models.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>

          <div
            className="model-selector-overrides-toggle"
            onClick={() => setShowOverrides((v) => !v)}
          >
            {showOverrides ? 'Hide' : 'Show'} per-role model overrides
          </div>

          {showOverrides && (
            <div className="model-selector-overrides">
              <h4>Per-Role Overrides (leave as default to use Default Model)</h4>
              {ROLE_LABELS.map(({ id, label }) => (
                <div key={id} className="model-selector-row">
                  <label>{label}</label>
                  <select
                    value={roleOverrides[id] || defaultModel}
                    onChange={(e) => handleRoleOverride(id, e.target.value)}
                  >
                    {models.map((m) => <option key={m} value={m}>{m}</option>)}
                  </select>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ModelSelector.jsx frontend/src/components/ModelSelector.css
git commit -m "feat: add ModelSelector component with Ollama model picker and localStorage persistence"
```

---

## Task 6: Update `frontend/src/api.js`

**Files:**
- Modify: `frontend/src/api.js`

- [ ] **Step 1: Read current `frontend/src/api.js`** to understand its structure before editing.

- [ ] **Step 2: Add `getModels` and update `sendMessageStream` to include `model_config_data`**

Replace the entire file:

```javascript
// frontend/src/api.js
const BASE_URL = 'http://localhost:8001';

export const api = {
  async listConversations() {
    const res = await fetch(`${BASE_URL}/api/conversations`);
    if (!res.ok) throw new Error('Failed to list conversations');
    return res.json();
  },

  async createConversation() {
    const res = await fetch(`${BASE_URL}/api/conversations`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}) });
    if (!res.ok) throw new Error('Failed to create conversation');
    return res.json();
  },

  async getConversation(id) {
    const res = await fetch(`${BASE_URL}/api/conversations/${id}`);
    if (!res.ok) throw new Error('Failed to get conversation');
    return res.json();
  },

  async getModels() {
    try {
      const res = await fetch(`${BASE_URL}/api/ollama/models`);
      if (!res.ok) return [];
      const data = await res.json();
      return data.models || [];
    } catch {
      return [];
    }
  },

  async sendMessageStream(conversationId, content, modelConfigData, onEvent) {
    const res = await fetch(
      `${BASE_URL}/api/conversations/${conversationId}/message/stream`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, model_config_data: modelConfigData }),
      }
    );
    if (!res.ok) throw new Error('Failed to send message');

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const event = JSON.parse(line.slice(6));
            onEvent(event.type, event);
          } catch {
            // skip malformed lines
          }
        }
      }
    }
  },
};
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/api.js
git commit -m "feat: add getModels to api.js and pass model_config_data in sendMessageStream"
```

---

## Task 7: Wire `ModelSelector` into `App.jsx`

**Files:**
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/App.css`

- [ ] **Step 1: Add `ModelSelector` import and `getStoredModelConfig` to `App.jsx`**

Add at the top of `App.jsx` after existing imports:

```jsx
import ModelSelector, { getStoredModelConfig } from './components/ModelSelector';
```

- [ ] **Step 2: Update `handleSendMessage` to pass `model_config_data`**

In `handleSendMessage`, replace the `sendMessageStream` call:

```jsx
await api.sendMessageStream(currentConversationId, content, getStoredModelConfig(), (eventType, event) => {
```

- [ ] **Step 3: Add `ModelSelector` to the render output**

In the `return` JSX, add `ModelSelector` above `Sidebar`:

```jsx
return (
  <div className="app">
    <div className="app-sidebar">
      <ModelSelector />
      <Sidebar
        conversations={conversations}
        currentConversationId={currentConversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
      />
    </div>
    <ChatInterface
      conversation={currentConversation}
      onSendMessage={handleSendMessage}
      isLoading={isLoading}
    />
  </div>
);
```

- [ ] **Step 4: Update `App.css` to style the sidebar wrapper**

Add at the bottom of `App.css`:

```css
.app-sidebar {
  display: flex;
  flex-direction: column;
  width: 260px;
  flex-shrink: 0;
  border-right: 1px solid #e0e0e0;
  height: 100vh;
  overflow-y: auto;
}
```

If `App.css` already styles `.app` with `display: flex`, remove the `border-right` from `.sidebar` in `Sidebar.css` to avoid double borders.

- [ ] **Step 5: Manual smoke test**

```
1. Start backend: python -m backend.main
2. Start frontend: cd frontend && npm run dev
3. Open http://localhost:5173
4. Click "Model Settings" in the sidebar — it should expand and show dropdowns
5. If Ollama is running with at least one model, dropdowns should populate
6. If Ollama is not running, should show the "No Ollama models found" message
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/App.jsx frontend/src/App.css
git commit -m "feat: integrate ModelSelector into App sidebar"
```

---

## Plan A Complete

At this point:
- Q&A mode runs entirely on local Ollama
- Users can select default model, chairman model, and per-role overrides
- Model choices persist across sessions via localStorage
- OpenRouter is fully removed

Proceed to **Plan B: Article Pipeline Backend**.
