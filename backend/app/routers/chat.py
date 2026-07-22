import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.db.session import SessionLocal
from app.services.retrieve import embed_query, search_chunks
from app.services.chat import build_prompt, call_cerebras, call_cerebras_stream

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    document_ids: list[int] | None = None   # empty/None = search all
    notebook_id: int | None = None


# ── Helpers ────────────────────────────────────────────────────────────────

def _has_chunks(notebook_id: int | None, document_ids: list[int] | None) -> bool:
    """Return True if there are any searchable chunks matching the given filters."""
    db = SessionLocal()
    try:
        filters: list[str] = []
        params: dict = {}
        if notebook_id is not None:
            filters.append("d.notebook_id = :notebook_id")
            params["notebook_id"] = notebook_id
        if document_ids:
            params["doc_ids"] = "{" + ",".join(str(i) for i in document_ids) + "}"
            filters.append("d.id = ANY(CAST(:doc_ids AS INT[]))")
        where = ("WHERE " + " AND ".join(filters)) if filters else ""
        sql = f"SELECT COUNT(*) FROM chunks c JOIN documents d ON d.id = c.document_id {where}"
        count = db.execute(text(sql), params).scalar()
        return count > 0
    finally:
        db.close()


def _save_exchange(notebook_id: int | None, question: str, answer: str, sources: list[dict]) -> None:
    """Persist the user question + assistant answer pair to the messages table."""
    if notebook_id is None:
        return
    db = SessionLocal()
    try:
        db.execute(
            text(
                "INSERT INTO messages (notebook_id, role, content, sources_json) "
                "VALUES (:nb, 'user', :content, '[]')"
            ),
            {"nb": notebook_id, "content": question},
        )
        db.execute(
            text(
                "INSERT INTO messages (notebook_id, role, content, sources_json) "
                "VALUES (:nb, 'assistant', :content, :sources)"
            ),
            {"nb": notebook_id, "content": answer, "sources": json.dumps(sources)},
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


# ── GET messages ───────────────────────────────────────────────────────────

@router.get("/messages")
def list_messages(notebook_id: int | None = None):
    """
    Return persisted chat messages, optionally filtered by notebook_id.
    Ordered by creation time ascending so the UI can render them in order.
    """
    db = SessionLocal()
    try:
        if notebook_id is not None:
            rows = db.execute(
                text(
                    "SELECT id, role, content, sources_json, created_at "
                    "FROM messages WHERE notebook_id = :nb ORDER BY created_at ASC"
                ),
                {"nb": notebook_id},
            ).fetchall()
        else:
            rows = db.execute(
                text(
                    "SELECT id, role, content, sources_json, created_at "
                    "FROM messages ORDER BY created_at ASC"
                )
            ).fetchall()

        return [
            {
                "id": row.id,
                "role": row.role,
                "content": row.content,
                "sources": json.loads(row.sources_json or "[]"),
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    finally:
        db.close()


# ── POST /chat (non-streaming, kept for backward compat) ───────────────────

@router.post("/chat")
def chat(request: ChatRequest):
    """
    RAG chat endpoint (non-streaming):
    embed_query -> search_chunks -> build_prompt -> call_cerebras
    """
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question must not be empty.")

    if not _has_chunks(request.notebook_id, request.document_ids):
        return {"answer": "Upload a document first.", "sources": []}

    query_embedding = embed_query(question)
    chunks = search_chunks(
        query_embedding,
        limit=5,
        document_ids=request.document_ids or None,
        notebook_id=request.notebook_id,
    )
    prompt = build_prompt(question, chunks)

    try:
        answer = call_cerebras(prompt)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    seen: set[tuple] = set()
    sources: list[dict] = []
    for chunk in chunks:
        key = (chunk["filename"], chunk["page_number"])
        if key not in seen:
            seen.add(key)
            sources.append({"filename": chunk["filename"], "page": chunk["page_number"]})

    return {"answer": answer, "sources": sources}


# ── POST /chat/stream (SSE streaming) ─────────────────────────────────────

@router.post("/chat/stream")
def chat_stream(request: ChatRequest):
    """
    RAG chat endpoint (streaming SSE):
    embed_query -> search_chunks -> build_prompt -> call_cerebras_stream
    Persists the exchange to the messages table after streaming completes.
    """
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question must not be empty.")

    if not _has_chunks(request.notebook_id, request.document_ids):
        def empty_stream():
            yield "data: Upload a document first.\n\n"
            yield "event: sources\ndata: []\n\n"
        return StreamingResponse(empty_stream(), media_type="text/event-stream")

    query_embedding = embed_query(question)
    chunks = search_chunks(
        query_embedding,
        limit=5,
        document_ids=request.document_ids or None,
        notebook_id=request.notebook_id,
    )
    prompt = build_prompt(question, chunks)

    # Deduplicate sources
    seen: set[tuple] = set()
    sources: list[dict] = []
    for chunk in chunks:
        key = (chunk["filename"], chunk["page_number"])
        if key not in seen:
            seen.add(key)
            sources.append({"filename": chunk["filename"], "page": chunk["page_number"]})

    notebook_id = request.notebook_id

    def generate():
        full_content = ""
        try:
            for text_chunk in call_cerebras_stream(prompt):
                if text_chunk:
                    full_content += text_chunk
                    lines = text_chunk.replace("\n", "\ndata: ")
                    yield f"data: {lines}\n\n"

            yield f"event: sources\ndata: {json.dumps(sources)}\n\n"

            # Persist the exchange after streaming completes
            _save_exchange(notebook_id, question, full_content, sources)

        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
