import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Union
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings

bearer_scheme = HTTPBearer()


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(subject: Union[str, int], extra: dict = {}) -> str:
    expire = datetime.utcnow() + timedelta(hours=settings.ACCESS_TOKEN_EXPIRE_HOURS)
    payload = {"sub": str(subject), "exp": expire, "type": "access", **extra}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(401, "Invalid token type")
        return payload
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    from app.services.github.user_service import UserService
    payload = decode_token(credentials.credentials)
    user = await UserService.get_by_id(payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(401, "User not found or inactive")
    return user


# ── GitHub Webhook Signature ──────────────────────────────────────────────────

def verify_github_signature(
    body: bytes,
    x_hub_signature_256: str = Header(...),
) -> bool:
    """Verify HMAC-SHA256 signature from GitHub webhook delivery."""
    if not x_hub_signature_256.startswith("sha256="):
        raise HTTPException(400, "Invalid signature format")

    expected = hmac.new(
        settings.GITHUB_WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()

    received = x_hub_signature_256[7:]  # strip "sha256="

    if not hmac.compare_digest(expected, received):
        raise HTTPException(401, "Webhook signature verification failed")

    return True


# ── GitHub App JWT (for API auth as the App) ─────────────────────────────────

def create_github_app_jwt() -> str:
    """Create a short-lived JWT to authenticate as the GitHub App itself."""
    import time
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.backends import default_backend

    try:
        with open(settings.GITHUB_PRIVATE_KEY_PATH, "rb") as f:
            private_key = f.read()

        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + 540,  # 9 minutes max
            "iss": settings.GITHUB_APP_ID,
        }
        return jwt.encode(payload, private_key, algorithm="RS256")
    except FileNotFoundError:
        raise RuntimeError(f"GitHub App private key not found at {settings.GITHUB_PRIVATE_KEY_PATH}")