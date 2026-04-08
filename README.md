# LLM Council

![llmcouncil](header.jpg)

The idea of this repo is that instead of asking a question to your favorite LLM provider, you can group them into your "LLM Council". This repo is a simple, local web app that uses multiple LLMs to collaboratively answer questions, review each other's work, and synthesize a final high-quality response.

## Two Operation Modes

### 1. Research Q&A Mode (Standard)
The classic 3-stage pipeline for general queries:
- **Stage 1: First opinions**: All council LLMs provide individual responses.
- **Stage 2: Review**: LLMs anonymously rank each other's responses based on accuracy and insight.
- **Stage 3: Final response**: A designated Chairman synthesizes all inputs into a single final answer.

### 2. Research Article Review Mode (Specialized)
A comprehensive 5-stage pipeline designed for academic and scientific papers:
- **Stage 0: Literature Lookup**: Automatically searches Semantic Scholar and arXiv for related papers.
- **Stage 1: Parallel Expert Reviews**: Multiple specialized subagents (e.g., Methodology Reviewer, Statistical Reviewer) provide structured critiques.
- **Stage 2: Peer Ranking**: Experts rank each other's reviews to find the most critical insights.
- **Stage 3a: Revised Article**: The Chairman rewrites the entire article, incorporating all valid suggestions.
- **Stage 3b: Review Report**: The Chairman provides a structured report explaining what was changed and why.
- **Output Generators**: Post-pipeline tools to transform the result into Grants, Slides, Clinical Reports, or Market Research.

## Setup

### 1. Install Dependencies
The project uses [uv](https://docs.astral.sh/uv/) for project management.

**Backend:**
```bash
uv sync
```

**Frontend:**
```bash
cd frontend
npm install
cd ..
```

### 2. Configure Local LLMs (Ollama)
This project is designed to run **locally via Ollama**. 
1. Install [Ollama](https://ollama.com/).
2. Pull the models you wish to use (e.g., `ollama pull llama3.2`).
3. The app will automatically discover your available models via `http://localhost:11434`.

### 3. Configure Models (Optional)
You can set default models and per-role overrides directly in the **Model Settings** panel within the app UI. These are persisted in your browser's `localStorage`.

## Running the Application

**Option 1: Use the start script**
```bash
./start.sh
```

**Option 2: Run manually**
Terminal 1 (Backend):
```bash
uv run python -m backend.main
```

Terminal 2 (Frontend):
```bash
cd frontend
npm run dev
```

Then open http://localhost:5173 in your browser.

## Tech Stack

- **Backend:** FastAPI (Python 3.10+), async httpx, Ollama API
- **Frontend:** React + Vite, react-markdown, diff-match-patch
- **Storage:** JSON files in `data/conversations/`
- **Package Management:** uv for Python, npm for JavaScript
