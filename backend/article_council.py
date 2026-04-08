"""5-stage article review council pipeline."""

import logging
import re
from typing import List, Dict, Any, Optional, Tuple, AsyncGenerator

from .ollama import query_model, query_agents_streaming, query_agents_parallel

logger = logging.getLogger(__name__)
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
    suggestions_match = re.search(r"SUGGESTIONS:\s*(.*)", raw_text, re.DOTALL | re.IGNORECASE)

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
        if response is None:
            logger.warning("Agent %s (%s) returned no response; skipping.", agent_id, agent_label)
            continue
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
        if resp is None:
            logger.warning("Agent %s returned no response in stage2; skipping.", agent["id"])
            continue
        full_text = resp.get("content", "")
        parsed = _parse_review_ranking(full_text)
        stage2_results.append({
            "agent_id": agent["id"],
            "agent_label": agent.get("label", agent["id"]),
            "ranking": full_text,
            "parsed_ranking": parsed,
        })

    if not stage2_results:
        logger.warning("stage2_rank_reviews: all agents failed, returning empty rankings.")

    return stage2_results, label_to_agent_id


def _parse_review_ranking(text: str) -> List[str]:
    """Extract 'Review X' labels from FINAL RANKING section."""
    if "FINAL RANKING:" in text:
        section = text.split("FINAL RANKING:")[1]
        numbered = re.findall(r"\d+\.\s*Review [A-Z]", section)
        if numbered:
            return [m.group() for item in numbered if (m := re.search(r"Review [A-Z]", item))]
        return re.findall(r"Review [A-Z]", section)
    return re.findall(r"Review [A-Z]", text)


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

    prompt = (
        "You are the Chairman of an expert LLM Council that has reviewed a research article.\n"
        "Multiple specialized reviewers have provided detailed feedback (shown below).\n"
        "Your task: rewrite the entire article incorporating all valid suggestions, improving clarity,\n"
        "structure, methodology description, and academic quality.\n\n"
        f"ORIGINAL ARTICLE:\n{original_article}\n\n"
        f"EXPERT REVIEWS:\n{reviews_summary}\n\n"
        "Provide the complete rewritten article below. Preserve all scientific content.\n"
        "Use academic writing standards. Format with markdown headers:"
    )

    response = await query_model(chairman, [{"role": "user", "content": prompt}])
    if response is None:
        logger.warning("stage3a_rewrite_article: chairman returned no response; returning original.")
        return original_article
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

    prompt = (
        "You are the Chairman of an expert LLM Council.\n"
        "You have just produced a rewritten version of a research article.\n"
        "Now write a structured review report explaining the changes.\n\n"
        f"EXPERT REVIEW FINDINGS:\n{reviews_summary}\n\n"
        "Format your report with these exact markdown sections:\n"
        "## Summary of Changes\n"
        "## Section-by-Section Improvements\n"
        "## Remaining Concerns\n"
        "## Priority Recommendations\n\n"
        "Be specific and actionable:"
    )

    response = await query_model(chairman, [{"role": "user", "content": prompt}])
    if response is None:
        logger.warning("stage3b_review_report: chairman returned no response.")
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

    context = (
        f"ORIGINAL ARTICLE:\n{original_article[:3000]}\n\n"
        f"REVIEW REPORT SUMMARY:\n{review_report[:1000]}\n\n"
        f"IMPROVED ARTICLE:\n{rewritten_article[:3000]}"
    )

    if generator_id == "market_research_reports":
        return await _run_market_research_multipass(generator, context, model_config)

    response = await query_model(
        generator["model"],
        [{"role": "user", "content": context}],
        system_prompt=generator["system_prompt"],
        timeout=180.0,
    )
    if response is None:
        logger.warning("run_output_generator: %s returned no response.", generator_id)
        return f"Error: {generator.get('label', generator_id)} generator failed to respond."
    return response.get("content", "")


async def _run_market_research_multipass(
    generator: Dict[str, Any],
    context: str,
    model_config: Optional[Dict[str, Any]],
) -> str:
    """
    Multi-pass approach for market research reports:
    Pass 1: Generate detailed outline (sections + subsections)
    Pass 2: Generate full content for all sections
    """
    model = generator["model"]

    outline_prompt = (
        f"{generator['system_prompt']}\n\n"
        "First, create a detailed outline for the market research report with all major sections and subsections.\n\n"
        f"{context}\n\n"
        "Provide the outline now:"
    )

    outline_resp = await query_model(model, [{"role": "user", "content": outline_prompt}], timeout=120.0)
    outline = outline_resp.get("content", "") if outline_resp else ""

    expand_prompt = (
        f"{generator['system_prompt']}\n\n"
        f"Using this outline:\n{outline}\n\n"
        f"And this source material:\n{context}\n\n"
        "Now write the full content for ALL sections. Be comprehensive and thorough in each section.\n"
        "Use markdown headers. This should be a complete, professional market research report:"
    )

    full_resp = await query_model(model, [{"role": "user", "content": expand_prompt}], timeout=300.0)
    if full_resp is None:
        logger.warning("_run_market_research_multipass: expansion pass failed; returning outline only.")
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
