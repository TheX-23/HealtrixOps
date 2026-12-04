"""AI diagnostics proxy router exposing /api/ai endpoints on the main backend."""

from typing import Optional
from urllib.parse import urlparse
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.auth import AuthContext, require_admin, require_operator
from app.config import settings

router = APIRouter()


def _ai_agent_base_url() -> str:
    """Derive the AI Agent service base URL from AI_MODULE_URL or default to localhost:8001."""
    if settings.AI_MODULE_URL:
        parsed = urlparse(settings.AI_MODULE_URL)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return "http://127.0.0.1:8001"


async def _forward_ai_request(
    method: str,
    path: str,
    x_admin_token: Optional[str] = None,
):
    base_url = _ai_agent_base_url()
    url = f"{base_url}/api/ai{path}"
    headers = {"X-Admin-Token": x_admin_token} if x_admin_token else {}

    try:
        proxy_timeout = max(settings.AI_MODULE_TIMEOUT * 3.0, 45.0)
        async with httpx.AsyncClient(timeout=proxy_timeout) as client:
            response = await client.request(method, url, headers=headers)
            if response.status_code >= 400:
                detail = response.json().get("detail", response.text) if response.text else "AI service error"
                raise HTTPException(status_code=response.status_code, detail=detail)
            return response.json()
    except HTTPException:
        raise
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"AI Agent service is not reachable at {base_url}. "
                "Start ai-agent on port 8001 or configure AI_MODULE_URL."
            ),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI diagnostics request failed: {type(exc).__name__}",
        )


@router.get("/status", dependencies=[Depends(require_operator)])
async def get_ai_status():
    return await _forward_ai_request("GET", "/status")


@router.post("/test/groq", dependencies=[Depends(require_admin)])
async def test_groq(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token")
):
    token = settings.AI_ADMIN_DIAGNOSTICS_TOKEN or x_admin_token
    return await _forward_ai_request("POST", "/test/groq", x_admin_token=token)


@router.post("/test/gemini", dependencies=[Depends(require_admin)])
async def test_gemini(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token")
):
    token = settings.AI_ADMIN_DIAGNOSTICS_TOKEN or x_admin_token
    return await _forward_ai_request("POST", "/test/gemini", x_admin_token=token)


@router.post("/test/failover", dependencies=[Depends(require_admin)])
async def test_failover(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token")
):
    token = settings.AI_ADMIN_DIAGNOSTICS_TOKEN or x_admin_token
    return await _forward_ai_request("POST", "/test/failover", x_admin_token=token)


@router.post("/test/incident", dependencies=[Depends(require_admin)])
async def test_incident(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token")
):
    token = settings.AI_ADMIN_DIAGNOSTICS_TOKEN or x_admin_token
    return await _forward_ai_request("POST", "/test/incident", x_admin_token=token)
