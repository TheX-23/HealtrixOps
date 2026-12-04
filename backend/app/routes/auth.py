"""Authentication session verification endpoints."""

from fastapi import APIRouter, Depends

from app.auth import AuthContext, get_current_auth, require_operator
from app.schemas.common import ok

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(auth: AuthContext = Depends(require_operator)):
    """Validate an interactive dashboard credential (admin or operator only)."""
    return ok(
        data={"actor": auth.actor, "role": auth.role},
        message="Authenticated successfully",
    )


@router.get("/session")
def get_session(auth: AuthContext = Depends(get_current_auth)):
    """Return the currently authenticated server-side actor and role."""
    return ok(
        data={"actor": auth.actor, "role": auth.role},
        message="Session is active",
    )
