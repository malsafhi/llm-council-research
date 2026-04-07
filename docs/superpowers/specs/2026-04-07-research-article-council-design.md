# Research Article LLM Council — Design Spec
**Date:** 2026-04-07
**Status:** Approved

---

## 1. Overview

Extend the existing LLM Council app to support two modes:

1. **Research Q&A mode** — existing 3-stage pipeline, unchanged
2. **Article Review mode** — new 5-stage pipeline using specialized subagents, local Ollama models, real-time literature search, an editable rewritten draft, and dedicated output generators

All LLM inference runs **locally via Ollama** (`http://localhost:11434`). No cloud API keys required. OpenRouter is removed.

---

## 2. Architecture

### Backend File Changes

| File | Change |
|------|--------|
| `backend/ollama.py` | New — replaces `openrouter.py` (which is deleted). Calls Ollama `/api/chat` endpoint. Same interface: `query_model()`, `query_models_parallel()` |
| `backend/config.py` | Updated — Ollama model names, subagent role definitions with system prompts |
| `backend/council.py` | Updated — swap OpenRouter client for Ollama client. Logic unchanged |
| `backend/article_council.py` | New — 5-stage article review pipeline |
| `backend/file_parser.py` | New — converts PDF/docx/txt uploads to plain text |
| `backend/literature_search.py` | New — Semantic Scholar + arXiv free API clients |
| `backend/main.py` | Updated — new `/api/article` endpoint, file upload endpoint |
| `backend/storage.py` | Minor update — store article mode results |

### Frontend File Changes

| File | Change |
|------|--------|
| `frontend/src/App.jsx` | Updated — mode toggle state, route to correct interface |
| `frontend/src/components/ModeToggle.jsx` | New — Research Q&A / Article Review tab toggle |
| `frontend/src/components/ModelSelector.jsx` | New — default model + per-role overrides + chairman model dropdowns, populated from `/api/ollama/models`, persisted in `localStorage` |
| `frontend/src/components/ArticleInput.jsx` | New — paste area + file upload + focus instructions + subagent checkboxes + output generator buttons |
| `frontend/src/components/ArticleStage0.jsx` | New — literature search results (10 papers) |
| `frontend/src/components/ArticleStage1.jsx` | New — tabbed subagent reviews with severity ratings |
| `frontend/src/components/ArticleStage2.jsx` | Reuse existing Stage2 pattern — peer rankings |
| `frontend/src/components/ArticleStage3a.jsx` | New — editable rewritten article with diff highlights, download, Send back to Council |
| `frontend/src/components/ArticleStage3b.jsx` | New — review report (structured, what changed + why) |
| `frontend/src/components/ArticleOutput.jsx` | New — output generator results (grants, slides, clinical, market report) |
| `frontend/src/api.js` | Updated — article endpoints, file upload, SSE streaming for article pipeline |

---

## 3. Ollama Client (`backend/ollama.py`)

- Base URL: `http://localhost:11434` (configurable via `OLLAMA_BASE_URL` env var)
- Uses `/api/chat` endpoint (OpenAI-compatible format)
- `query_model(model, messages, system_prompt, timeout)` — single async call
- `query_models_parallel(agents, messages)` — parallel calls via `asyncio.gather()`
- Each agent definition includes `model` + `system_prompt` so different roles can use different models or the same model with different prompts
- Graceful degradation: returns `None` on failure, pipeline continues with successful responses

---

## 4. Subagent Roles (`backend/config.py`)

### Tier 1 — Core Reviewers (always active, run in parallel)

| Role | Focus |
|------|-------|
| `language_editor` | Grammar, clarity, academic tone, readability |
| `structure_critic` | Logical flow, section organization, argument progression |
| `methodology_reviewer` | Research design, validity, soundness of evidence |
| `argument_evaluator` | Strength of claims, logical consistency, gap analysis |
| `peer_review` | Systematic manuscript evaluation (journal-style) |
| `citation_checker` | Proper referencing, citation style (APA/IEEE/etc.), missing sources |
| `abstract_reviewer` | Does the abstract accurately represent the full paper? |
| `conclusion_analyst` | Are conclusions justified by the findings? |

### Tier 2 — Deep Analysis (user-selectable via checkboxes)

| Role | Focus |
|------|-------|
| `literature_reviewer` | Coverage of related work, missing key references |
| `statistical_reviewer` | Validity of data analysis, correct use of statistics |
| `novelty_assessor` | Originality of contribution vs. existing work |
| `figure_table_reviewer` | Quality of visuals, captions, data representation |
| `technical_terminology_checker` | Correct use of domain-specific terms |
| `reproducibility_reviewer` | Can the experiment/method be reproduced from the description? |
| `hypothesis_generation` | Scientific hypothesis development from the article's findings |

### Tier 3 — Output Generators (user-triggered, dedicated pipelines)

| Role | Output |
|------|--------|
| `research_grants` | Structured NSF/NIH/DOE proposal based on the article |
| `scientific_slides` | Slide deck outline + content for research presentation |
| `clinical_reports` | Medical documentation formatted to clinical standards |
| `market_research_reports` | Comprehensive 50+ page structured market analysis report |

Each role is defined as:
```python
{
    "id": "language_editor",
    "tier": 1,
    "model": "llama3.2",  # configurable per role
    "system_prompt": "You are an expert academic language editor..."
}
```

---

## 5. Article Review Pipeline (`backend/article_council.py`)

### Stage 0 — Literature Lookup
- Extracts title + keywords from article text (first 500 chars heuristic or explicit title field)
- Queries **Semantic Scholar API** (`https://api.semanticscholar.org/graph/v1`) — free, no key
- Queries **arXiv API** (`http://export.arxiv.org/api/query`) — free, no key
- Returns top 10 papers: title, authors, year, abstract snippet, URL
- Results injected as shared context into all Stage 1 agents

### Stage 1 — Parallel Subagent Reviews
- All active agents (Tier 1 always + selected Tier 2) run concurrently via `asyncio.gather()`
- Each agent receives: article text + literature context + optional focus instructions + its system prompt
- Each agent returns structured output:
  ```
  FINDINGS: <specific issues found>
  SEVERITY: [critical | high | medium | low]
  SUGGESTIONS: <concrete improvement suggestions>
  ```

### Stage 2 — Peer Ranking
- Same logic as existing `stage2_collect_rankings()` in `council.py`
- Agents rank each other's reviews anonymously
- Aggregate ranking computed

### Stage 3a — Chairman Rewrite
- Chairman model receives: original article + all Stage 1 reviews + Stage 2 aggregate rankings
- Produces: complete improved draft of the article
- Streamed to frontend, displayed in editable rich-text panel

### Stage 3b — Chairman Review Report
- Chairman produces structured report:
  - Summary of changes made
  - Per-section breakdown of improvements
  - Remaining open concerns
  - Highest-priority recommendations

### Output Generators (user-triggered, post-pipeline)
- Each generator receives: original article + Stage 3a rewritten draft + Stage 3b report
- Runs independently, results shown in `ArticleOutput` component
- `market_research_reports` uses a multi-pass approach (outline → sections → full report) due to length

---

## 6. Literature Search (`backend/literature_search.py`)

### Semantic Scholar
- Endpoint: `GET https://api.semanticscholar.org/graph/v1/paper/search`
- Query: article title + top 3 keywords extracted from abstract
- Fields: `title,authors,year,abstract,url`
- Returns top 5 results

### arXiv
- Endpoint: `GET http://export.arxiv.org/api/query`
- Query: same keywords, `max_results=5`
- Parses Atom XML response
- Returns top 5 results

Combined: deduplicate by title similarity, return top 10 unique papers.

---

## 7. File Parser (`backend/file_parser.py`)

| Format | Library |
|--------|---------|
| `.pdf` | `pymupdf` (fitz) |
| `.docx` | `python-docx` |
| `.txt` | built-in |

Max file size: 10MB. Returns plain text string. Uploaded via `POST /api/upload` (multipart form data), returns `{ "text": "..." }`.

---

## 8. Frontend UI

### Model Selector
A persistent panel (sidebar or settings drawer) lets the user:
- See all available Ollama models (fetched live from `GET http://localhost:11434/api/tags`)
- Set a **default model** used by all subagents
- Override the model **per subagent role** individually (optional — collapses by default)
- Set the **Chairman model** separately

Model selection is stored in `localStorage` and sent with every pipeline request so the backend uses the user's chosen models instead of the config defaults.

### Mode Toggle
Two tabs at the top of the app: **Research Q&A** | **Article Review**. Q&A mode renders the existing `ChatInterface`. Article mode renders the new `ArticleInput` + results panels.

### Article Input Panel
- Multiline textarea for paste (auto-resizes)
- File picker: accepts `.pdf`, `.docx`, `.txt`
- Optional focus instructions field
- Tier 2 subagent checkboxes (all unchecked by default)
- Output generator buttons (trigger after main pipeline completes)
- Submit button: "Submit to Council"

### Results Display (progressive streaming via SSE)
```
Stage 0: Literature Found       ← 10 paper cards with links
Stage 1: Subagent Reviews       ← tab per active agent, severity badge
Stage 2: Peer Rankings          ← reuse existing Stage2 component pattern
Stage 3a: Revised Article       ← editable, diff-highlighted, download button
Stage 3b: Review Report         ← structured sections, collapsible
[Output]: Generated Artifact    ← shown when output generator completes
```

### Stage 3a Editable Article
- Two view modes: **Preview** (rendered markdown + diff highlights) and **Edit** (contenteditable)
- Diff highlights: green = added content, red = removed content vs. original
- Toolbar in Edit mode: Bold, Italic, Heading levels
- **Send back to Council** button: re-submits the edited article as a new review cycle
- **Download** button: exports as `.md`, `.txt`, or `.docx`

### Iterative Improvement Loop
User can cycle: Council rewrites → user edits → Council reviews again → repeat until satisfied. Each cycle is stored as a separate message in the conversation history.

---

## 9. API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/ollama/models` | List available Ollama models (proxies Ollama `/api/tags`) |
| `POST` | `/api/upload` | Upload article file, returns extracted text |
| `POST` | `/api/conversations/{conversation_id}/message/stream` | Q&A pipeline (existing, updated to accept `model_config`) |
| `POST` | `/api/article/{conversation_id}/review/stream` | Article pipeline, SSE stream (accepts `model_config`) |
| `POST` | `/api/article/{conversation_id}/output/{generator}` | Run a specific output generator |

SSE event types for article stream:
- `stage0_complete` — literature results
- `stage1_start` / `stage1_complete` — subagent reviews
- `stage2_complete` — peer rankings
- `stage3a_complete` — rewritten article
- `stage3b_complete` — review report
- `complete` — pipeline done
- `error` — failure event

---

## 10. Configuration

Model defaults live in `backend/config.py` as fallbacks only:

```python
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = "llama3.2"
CHAIRMAN_MODEL = "llama3.2"
```

**User-selected models override config defaults at runtime.** The frontend sends a `model_config` object with every pipeline request:

```json
{
  "default_model": "llama3.2",
  "chairman_model": "mistral",
  "role_overrides": {
    "language_editor": "qwen2.5",
    "statistical_reviewer": "deepseek-r1"
  }
}
```

The backend merges this with config defaults (request values take precedence). A new `GET /api/ollama/models` endpoint proxies `GET http://localhost:11434/api/tags` so the frontend can populate the model selector dropdowns without hardcoding model names.

---

## 11. Out of Scope

- Authentication / multi-user support
- Cloud model fallback (Ollama only)
- Real-time collaboration / shared editing
- Citation database integration beyond Semantic Scholar + arXiv
- Automatic visual generation for market research reports (text-only output)
