"""FastAPI router for Healtrix AI Copilot with session isolation and rate limiting."""

import hashlib
import json
import time
from collections import defaultdict, deque
from typing import Deque, Dict, List
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_operator
from app.database import get_db
from app.models.chat import ChatConversation, ChatMessage
from app.schemas.chat import ChatMessageRequest, ConversationCreate
from app.schemas.common import ok
from app.services.chat_service import generate_reply, stream_reply

router = APIRouter(prefix="/api/chat", tags=["AI Copilot"])

# Per-session in-memory rate limiter (30 requests per 60 seconds)
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)
_RATE_LIMIT = 30
_RATE_WINDOW = 60.0


def _require_session(
    x_session_id: str = Header(..., alias="X-Session-ID"),
    auth: AuthContext = Depends(require_operator),
) -> str:
    sid = x_session_id.strip()
    if not sid or len(sid) < 8 or len(sid) > 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid X-Session-ID header is required.",
        )
    return hashlib.sha256(f"{auth.actor}:{sid}".encode()).hexdigest()


def _check_rate_limit(session_id: str) -> None:
    now = time.time()
    bucket = _RATE_BUCKETS[session_id]
    while bucket and now - bucket[0] > _RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= _RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment before sending more messages.",
        )
    bucket.append(now)


def _serialize_conv(c: ChatConversation) -> dict:
    return {
        "id": c.id,
        "title": c.title,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }


def _serialize_msg(m: ChatMessage) -> dict:
    tools = []
    if m.tools_used:
        try:
            tools = json.loads(m.tools_used)
        except Exception:
            tools = []
    return {
        "id": m.id,
        "conversation_id": m.conversation_id,
        "role": m.role,
        "content": m.content,
        "provider": m.provider,
        "tools_used": tools,
        "created_at": m.created_at.isoformat(),
    }


@router.post("/conversations")
def create_conversation(
    payload: ConversationCreate,
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    conv = ChatConversation(
        session_id=session_id,
        title=(payload.title or "New Conversation").strip()[:200],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ok(data=_serialize_conv(conv), message="Conversation created")


@router.get("/conversations")
def list_conversations(
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatConversation)
        .filter(ChatConversation.session_id == session_id)
        .order_by(ChatConversation.updated_at.desc())
        .all()
    )
    return ok(data=[_serialize_conv(r) for r in rows])


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: int,
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.session_id == session_id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ok(data=[_serialize_msg(m) for m in conv.messages])


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.session_id == session_id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    return ok(data={"deleted": True}, message="Conversation deleted")


def _prepare_conversation_and_history(
    payload: ChatMessageRequest, session_id: str, db: Session
) -> tuple[ChatConversation, List[dict]]:
    if payload.conversation_id:
        conv = (
            db.query(ChatConversation)
            .filter(
                ChatConversation.id == payload.conversation_id,
                ChatConversation.session_id == session_id,
            )
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        title = payload.message.strip()[:60] or "New Conversation"
        conv = ChatConversation(session_id=session_id, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    user_msg = ChatMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    db.commit()
    db.refresh(conv)

    history = [
        {"role": m.role, "content": m.content}
        for m in conv.messages[-16:]
    ]
    return conv, history


@router.post("/message")
def send_message(
    payload: ChatMessageRequest,
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    _check_rate_limit(session_id)
    conv, history = _prepare_conversation_and_history(payload, session_id, db)

    try:
        reply_text, provider, tools_used = generate_reply(history, db)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        provider=provider,
        tools_used=json.dumps(tools_used),
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return ok(
        data={
            "conversation": _serialize_conv(conv),
            "message": _serialize_msg(assistant_msg),
        }
    )


@router.post("/stream")
def stream_message(
    payload: ChatMessageRequest,
    session_id: str = Depends(_require_session),
    db: Session = Depends(get_db),
):
    _check_rate_limit(session_id)
    conv, history = _prepare_conversation_and_history(payload, session_id, db)

    def event_generator():
        yield f"data: {json.dumps({'type': 'conversation', 'conversation': _serialize_conv(conv)})}\n\n"
        full_text: List[str] = []
        provider_used = "groq"
        tools_used: List[str] = []

        for evt in stream_reply(history, db):
            if evt.get("type") == "token":
                full_text.append(evt["content"])
            elif evt.get("type") in ("meta", "done"):
                provider_used = evt.get("provider", provider_used)
                tools_used = evt.get("tools_used", tools_used)
            yield f"data: {json.dumps(evt)}\n\n"

        if full_text:
            assistant_msg = ChatMessage(
                conversation_id=conv.id,
                role="assistant",
                content="".join(full_text),
                provider=provider_used,
                tools_used=json.dumps(tools_used),
            )
            db.add(assistant_msg)
            db.commit()

    return StreamingResponse(event_generator(), media_type="text/event-stream")
