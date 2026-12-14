import secrets

from fastapi import Header, HTTPException

from app.core.config import settings


def auth_enabled() -> bool:
    """The key is enforced only in production; local development and tests run open."""
    return settings.app_env == "production"


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not auth_enabled():
        return
    expected = settings.api_key
    # Fails closed: with no key configured, nothing matches
    if not expected or not x_api_key or not secrets.compare_digest(
        x_api_key.encode(), expected.encode()
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def validate_production_config() -> None:
    if auth_enabled() and not settings.api_key:
        raise RuntimeError("API_KEY must be set when APP_ENV=production")