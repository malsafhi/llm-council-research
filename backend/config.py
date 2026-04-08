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
