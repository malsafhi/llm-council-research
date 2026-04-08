"""FastAPI backend for LLM Council."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import uuid
import json
import asyncio

import os
import tempfile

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
from fastapi import UploadFile, File
from .file_parser import parse_file, UnsupportedFileTypeError
from .article_council import run_article_pipeline, run_output_generator

app = FastAPI(title="LLM Council API")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""
    pass


class SendMessageRequest(BaseModel):
    """Request to send a message in a conversation."""
    content: str
    model_config_data: Optional[Dict[str, Any]] = None


class ArticleReviewRequest(BaseModel):
    """Request to run the article review pipeline."""
    article_text: str = Field(..., max_length=200000)
    focus_instructions: str = Field("", max_length=5000)
    selected_tier2_ids: List[str] = []
    model_config_data: Optional[Dict[str, Any]] = None


class ConversationMetadata(BaseModel):
    """Conversation metadata for list view."""
    id: str
    created_at: str
    title: str
    message_count: int


class Conversation(BaseModel):
    """Full conversation with all messages."""
    id: str
    created_at: str
    title: str
    messages: List[Dict[str, Any]]


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "service": "LLM Council API"}


@app.get("/api/ollama/models")
async def get_ollama_models():
    """List all locally available Ollama models."""
    models = await list_models()
    return {"models": models}


@app.get("/api/conversations", response_model=List[ConversationMetadata])
async def list_conversations():
    """List all conversations (metadata only)."""
    return storage.list_conversations()


@app.post("/api/conversations", response_model=Conversation)
async def create_conversation(request: CreateConversationRequest):
    """Create a new conversation."""
    conversation_id = str(uuid.uuid4())
    conversation = storage.create_conversation(conversation_id)
    return conversation


@app.get("/api/conversations/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """Get a specific conversation with all its messages."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@app.post("/api/conversations/{conversation_id}/message")
async def send_message(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and run the 3-stage council process.
    Returns the complete response with all stages.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    # Add user message
    storage.add_user_message(conversation_id, request.content)

    # If this is the first message, generate a title
    if is_first_message:
        title = await generate_conversation_title(request.content)
        storage.update_conversation_title(conversation_id, title)

    # Run the 3-stage council process
    stage1_results, stage2_results, stage3_result, metadata = await run_full_council(
        request.content, request.model_config_data
    )

    # Add assistant message with all stages
    storage.add_assistant_message(
        conversation_id,
        stage1_results,
        stage2_results,
        stage3_result
    )

    # Return the complete response with metadata
    return {
        "stage1": stage1_results,
        "stage2": stage2_results,
        "stage3": stage3_result,
        "metadata": metadata
    }


@app.post("/api/conversations/{conversation_id}/message/stream")
async def send_message_stream(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and stream the 3-stage council process.
    Returns Server-Sent Events as each stage completes.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    async def event_generator():
        try:
            # Add user message
            storage.add_user_message(conversation_id, request.content)

            # Start title generation in parallel (don't await yet)
            title_task = None
            if is_first_message:
                title_task = asyncio.create_task(generate_conversation_title(request.content))

            # Stage 1: Collect responses
            yield f"data: {json.dumps({'type': 'stage1_start'})}\n\n"
            stage1_results = await stage1_collect_responses(request.content, request.model_config_data)
            yield f"data: {json.dumps({'type': 'stage1_complete', 'data': stage1_results})}\n\n"

            # Stage 2: Collect rankings
            yield f"data: {json.dumps({'type': 'stage2_start'})}\n\n"
            stage2_results, label_to_model = await stage2_collect_rankings(request.content, stage1_results, request.model_config_data)
            aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)
            yield f"data: {json.dumps({'type': 'stage2_complete', 'data': stage2_results, 'metadata': {'label_to_model': label_to_model, 'aggregate_rankings': aggregate_rankings}})}\n\n"

            # Stage 3: Synthesize final answer
            yield f"data: {json.dumps({'type': 'stage3_start'})}\n\n"
            stage3_result = await stage3_synthesize_final(request.content, stage1_results, stage2_results, request.model_config_data)
            yield f"data: {json.dumps({'type': 'stage3_complete', 'data': stage3_result})}\n\n"

            # Wait for title generation if it was started
            if title_task:
                title = await title_task
                storage.update_conversation_title(conversation_id, title)
                yield f"data: {json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

            # Save complete assistant message
            storage.add_assistant_message(
                conversation_id,
                stage1_results,
                stage2_results,
                stage3_result
            )

            # Send completion event
            yield f"data: {json.dumps({'type': 'complete'})}\n\n"

        except Exception as e:
            # Send error event
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@app.post("/api/upload")
async def upload_article(file: UploadFile = File(...)):
    """Upload a research article file (.pdf, .docx, .txt). Returns extracted plain text."""
    suffix = os.path.splitext(file.filename or "")[1].lower() or ".tmp"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        MAX_BYTES = 10 * 1024 * 1024
        content = await file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(status_code=413, detail="File too large. Maximum 10MB.")
        tmp.write(content)
        tmp_path = tmp.name

    try:
        text = parse_file(tmp_path, file.content_type or "")
    except UnsupportedFileTypeError as e:
        raise HTTPException(status_code=422, detail=str(e))
    finally:
        os.unlink(tmp_path)

    return {"text": text, "filename": file.filename, "char_count": len(text)}


@app.post("/api/article/{conversation_id}/review/stream")
async def article_review_stream(conversation_id: str, request: ArticleReviewRequest):
    """Run the 5-stage article review pipeline and stream SSE events."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    is_first_message = len(conversation["messages"]) == 0
    storage.add_user_message(conversation_id, f"[Article Review] {request.article_text[:100]}...")

    async def event_generator():
        collected = {"stage0": [], "stage1": [], "stage2": [], "stage3a": "", "stage3b": ""}

        try:
            title_task = None
            if is_first_message:
                title_task = asyncio.create_task(
                    _generate_article_title(request.article_text, request.model_config_data)
                )

            async for event in run_article_pipeline(
                request.article_text,
                request.focus_instructions,
                request.selected_tier2_ids,
                request.model_config_data,
            ):
                t = event.get("type", "")
                if t == "stage0_complete":
                    collected["stage0"] = event.get("data", [])
                elif t == "stage1_complete":
                    collected["stage1"] = event.get("data", [])
                elif t == "stage2_complete":
                    collected["stage2"] = event.get("data", [])
                elif t == "stage3a_complete":
                    collected["stage3a"] = event.get("data", "")
                elif t == "stage3b_complete":
                    collected["stage3b"] = event.get("data", "")
                elif t == "complete":
                    storage.add_article_message(
                        conversation_id,
                        request.article_text,
                        collected["stage0"],
                        collected["stage1"],
                        collected["stage2"],
                        collected["stage3a"],
                        collected["stage3b"],
                    )
                    if is_first_message and title_task is not None:
                        title = await title_task
                        storage.update_conversation_title(conversation_id, title)
                        yield f"data: {json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

                yield f"data: {json.dumps(event)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


async def _generate_article_title(article_text: str, model_config: Optional[Dict[str, Any]]) -> str:
    from .ollama import query_model as _qm
    from .config import CHAIRMAN_MODEL as _CM
    chairman = (model_config or {}).get("chairman_model", _CM)
    prompt = f"Generate a 4-6 word title for this research article. No quotes.\n\n{article_text[:500]}\n\nTitle:"
    resp = await _qm(chairman, [{"role": "user", "content": prompt}], timeout=30.0)
    title = (resp or {}).get("content", "Research Article Review").strip().strip("\"'")
    return title[:50]


@app.post("/api/article/{conversation_id}/output/{generator_id}")
async def run_article_output(
    conversation_id: str,
    generator_id: str,
    request: ArticleReviewRequest,
):
    """Run a specific output generator (research_grants, scientific_slides, clinical_reports, market_research_reports)."""
    valid_generators = {"research_grants", "scientific_slides", "clinical_reports", "market_research_reports"}
    if generator_id not in valid_generators:
        raise HTTPException(status_code=404, detail=f"Unknown generator: {generator_id}")

    result = await run_output_generator(
        generator_id=generator_id,
        original_article=request.article_text,
        rewritten_article="",
        review_report="",
        model_config=request.model_config_data,
    )
    return {"generator_id": generator_id, "content": result}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
