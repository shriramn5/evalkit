import base64

import bcrypt
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from backend.api.auth import require_basic_auth
from backend.config.models import AuthConfig, AuthUser, Config, PlatformConfig


def _mk_cfg(auth_enabled: bool, users: list[AuthUser]) -> Config:
    return Config(
        platform=PlatformConfig(
            name="T",
            base_url="https://e",
            auth={"type": "bearer", "token": "t"},
            pagination={"type": "page"},
            endpoints={"messages": "/m"},
            schema_map={
                "id": "id",
                "session_id": "sid",
                "user_id": "uid",
                "agent_name": "agent",
                "timestamp": "ts",
                "user_input": "input",
                "agent_output": "out",
                "output_type": {"literal": "text"},
                "metadata_passthrough": True,
            },
        ),
        auth=AuthConfig(enabled=auth_enabled, users=users),
    )


def _mk_request(header_val: str | None) -> Request:
    scope = {
        "type": "http",
        "headers": [],
        "method": "GET",
        "path": "/",
    }
    if header_val is not None:
        scope["headers"].append((b"authorization", header_val.encode()))
    return Request(scope)


def _bcrypt(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=4)).decode()


def _basic(u: str, p: str) -> str:
    return "Basic " + base64.b64encode(f"{u}:{p}".encode()).decode()


def test_auth_disabled_returns_anonymous():
    cfg = _mk_cfg(False, [])
    assert require_basic_auth(_mk_request(None), cfg) == "anonymous"


def test_auth_valid_creds_returns_username():
    cfg = _mk_cfg(True, [AuthUser(username="u", password_hash=_bcrypt("p"))])
    assert require_basic_auth(_mk_request(_basic("u", "p")), cfg) == "u"


def test_auth_missing_header_raises_401():
    cfg = _mk_cfg(True, [AuthUser(username="u", password_hash=_bcrypt("p"))])
    with pytest.raises(HTTPException) as e:
        require_basic_auth(_mk_request(None), cfg)
    assert e.value.status_code == 401


def test_auth_invalid_password_raises_401():
    cfg = _mk_cfg(True, [AuthUser(username="u", password_hash=_bcrypt("p"))])
    with pytest.raises(HTTPException) as e:
        require_basic_auth(_mk_request(_basic("u", "wrong")), cfg)
    assert e.value.status_code == 401
