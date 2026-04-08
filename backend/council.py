"""3-stage LLM Council orchestration for Q&A mode."""

import logging
import re
from collections import defaultdict
from typing import List, Dict, Any, Tuple, Optional

from .ollama import query_agents_parallel, query_model
from .config import QA_COUNCIL_MODELS, CHAIRMAN_MODEL

logger = logging.getLogger(__name__)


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


async def stage1_collect_responses(
    user_query: str,
    model_config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Stage 1: Collect individual responses from all council models."""
    agents = resolve_qa_agents(model_config)
    messages = [{"role": "user", "content": user_query}]
    responses = await query_agents_parallel(agents, messages)

    return [
        {
            "model": agent["model"],
            "agent_id": agent["id"],
            "response": responses[agent["id"]].get("content", ""),
        }
        for agent in agents
        if responses.get(agent["id"]) is not None
    ]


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

IMPORTANT: Format EXACTLY as:
- Start with "FINAL RANKING:" (all caps, with colon)
- List responses best to worst as a numbered list
- Each line: number, period, space, then ONLY the label (e.g., "1. Response A")
- No other text after the ranking section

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


def parse_ranking_from_text(ranking_text: str) -> List[str]:
    """Extract 'Response X' labels from FINAL RANKING section."""
    if "FINAL RANKING:" in ranking_text:
        parts = ranking_text.split("FINAL RANKING:")
        if len(parts) >= 2:
            ranking_section = parts[1]
            numbered_matches = re.findall(r'\d+\.\s*Response [A-Z]', ranking_section)
            if numbered_matches:
                return [re.search(r'Response [A-Z]', m).group() for m in numbered_matches]
            return re.findall(r'Response [A-Z]', ranking_section)
    return re.findall(r'Response [A-Z]', ranking_text)


def calculate_aggregate_rankings(
    stage2_results: List[Dict[str, Any]],
    label_to_model: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Compute average rank position across all peer evaluations."""
    model_positions: Dict[str, List[int]] = defaultdict(list)

    for ranking in stage2_results:
        parsed_ranking = parse_ranking_from_text(ranking["ranking"])
        for position, label in enumerate(parsed_ranking, start=1):
            if label in label_to_model:
                model_positions[label_to_model[label]].append(position)

    aggregate = [
        {
            "model": model,
            "average_rank": round(sum(positions) / len(positions), 2),
            "rankings_count": len(positions),
        }
        for model, positions in model_positions.items()
        if positions
    ]
    aggregate.sort(key=lambda x: x["average_rank"])
    return aggregate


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


async def run_full_council(
    user_query: str,
    model_config: Optional[Dict[str, Any]] = None,
) -> Tuple[List, List, Dict, Dict]:
    """Run the complete 3-stage council process."""
    stage1_results = await stage1_collect_responses(user_query, model_config)
    if not stage1_results:
        return [], [], {"model": "error", "response": "All models failed to respond."}, {}

    stage2_results, label_to_model = await stage2_collect_rankings(
        user_query, stage1_results, model_config
    )
    aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)
    stage3_result = await stage3_synthesize_final(
        user_query, stage1_results, stage2_results, model_config
    )

    metadata = {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings}
    return stage1_results, stage2_results, stage3_result, metadata
