import base64
import logging
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status

from ..config import get_config
from ..config.models import Config

log = logging.getLogger("evalkit.auth")


def _parse_basic(header: Optional[str]) -> Optional[tuple[str, str]]:
    if not header or not header.lower().startswith("basic "):
        return None
    try:
        raw = base64.b64decode(header.split(" ", 1)[1]).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    if ":" not in raw:
        return None
    user, _, pw = raw.partition(":")
    return user, pw


def _verify_user(cfg: Config, username: str, password: str) -> bool:
    for u in cfg.auth.users:
        if u.username == username:
            try:
                return bcrypt.checkpw(password.encode("utf-8"), u.password_hash.encode("utf-8"))
            except ValueError:
                return False
    return False


def require_basic_auth(request: Request, cfg: Config = Depends(get_config)) -> str:
    """FastAPI dependency. Returns the authenticated username or raises 401.

    When `auth.enabled` is false, returns a synthetic `"anonymous"` username so
    downstream code can still stamp reviewer_id.
    """
    if not cfg.auth.enabled:
        return "anonymous"

    header = request.headers.get("Authorization")
    parsed = _parse_basic(header)
    if parsed is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Basic auth header",
            headers={"WWW-Authenticate": 'Basic realm="EvalKit"'},
        )
    username, password = parsed
    if not _verify_user(cfg, username, password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": 'Basic realm="EvalKit"'},
        )
    return username


def log_auth_status(cfg: Config) -> None:
    if not cfg.auth.enabled:
        log.warning("[auth] Authentication disabled via config")
    else:
        log.info("[auth] Basic authentication enabled (%d user(s))", len(cfg.auth.users))
