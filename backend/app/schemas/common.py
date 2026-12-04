"""Common response schemas."""

from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standardized frontend-friendly API response envelope."""

    success: bool = True
    message: str = "OK"
    data: Optional[T] = None


def ok(data: Any = None, message: str = "OK") -> dict:
    """Helper to build a consistent success response dictionary."""
    return {"success": True, "message": message, "data": data}
