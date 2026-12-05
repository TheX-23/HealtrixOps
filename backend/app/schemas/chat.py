"""Pydantic schemas for Healtrix AI Copilot."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: Optional[str] = Field(default="New Conversation", max_length=200)


class ChatMessageRequest(BaseModel):
    conversation_id: Optional[int] = None
    message: str = Field(..., min_length=1, max_length=8000)


class ChatMessageOut(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    provider: Optional[str] = None
    tools_used: Optional[List[str]] = None
    created_at: str


class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str
