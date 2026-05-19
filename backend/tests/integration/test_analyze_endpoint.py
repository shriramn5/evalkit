import base64

import bcrypt
import yaml
from fastapi.testclient import TestClient

import backend.main as app_module
from backend.config.config_loader import load_config, set_config_for_testing


def _cfg(tmp_path, *, llm_enabled: bool):
    pw = bcrypt.hashpw(b"p", bcrypt.gensalt(rounds=4)).decode()
    cfg = {
        "platform": {
            "name": "Plat",
            "base_url": "https://example.com",
            "auth": {"type": "bearer", "token": "t"},
            "pagination": {"type": "page"},
            "endpoints": {"messages": "/m", "attachments_allowlist": []},
            "schema_map": {
                "id": "id",
                "session_id": "sid",
                "user_id": "uid",
                "agent_name": "a",
                "timestamp": "ts",
                "user_input": "q",
                "agent_output": "o",
                "output_type": {"literal": "text"},
                "metadata_passthrough": True,
            },
        },
        "storage": {"provider": "sqlite", "sqlite": {"path": str(tmp_path / "t.db")}},
        "auth": {"enabled": True, "users": [{"username": "u", "password_hash": pw}]},
    }
    if llm_enabled:
        cfg["llm"] = {
            "enabled": True,
            "provider": "openai",
            "system_prompt": "sp",
            "openai": {"api_key": "sk-test", "model": "gpt-4o-mini", "timeout_seconds": 5},
        }
    else:
        cfg["llm"] = {"enabled": False}
    p = tmp_path / "evalkit.config.yaml"
    p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return str(p)


def _auth():
    return {"Authorization": "Basic " + base64.b64encode(b"u:p").decode()}


def test_analyze_returns_503_when_llm_disabled(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALKIT_CONFIG", _cfg(tmp_path, llm_enabled=False))
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.post(
            "/api/analyze",
            json={"session_id": "s", "selected_message_ids": ["m1"]},
            headers=_auth(),
        )
        assert r.status_code == 503
        assert r.json()["detail"]["reason"] == "llm_disabled"


def test_analyze_rejects_empty_selection(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALKIT_CONFIG", _cfg(tmp_path, llm_enabled=True))
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.post(
            "/api/analyze",
            json={"session_id": "s", "selected_message_ids": []},
            headers=_auth(),
        )
        assert r.status_code == 400
