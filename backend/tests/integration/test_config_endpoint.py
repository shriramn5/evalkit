import bcrypt
import yaml
from fastapi.testclient import TestClient

import backend.main as app_module
from backend.config.config_loader import load_config, set_config_for_testing


def _cfg_yaml(tmp_path, *, auth_enabled=True, llm_enabled=False) -> str:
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
        "auth": {"enabled": auth_enabled, "users": [{"username": "u", "password_hash": pw}] if auth_enabled else []},
        "llm": {"enabled": llm_enabled},
    }
    p = tmp_path / "evalkit.config.yaml"
    p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return str(p)


def test_health_open(tmp_path, monkeypatch):
    path = _cfg_yaml(tmp_path)
    monkeypatch.setenv("EVALKIT_CONFIG", path)
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


def test_runtime_config_reports_flags(tmp_path, monkeypatch):
    path = _cfg_yaml(tmp_path, auth_enabled=False, llm_enabled=False)
    monkeypatch.setenv("EVALKIT_CONFIG", path)
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.get("/api/config")
        assert r.status_code == 200
        body = r.json()
        assert body["auth_enabled"] is False
        assert body["llm_enabled"] is False
        assert body["storage_provider"] == "sqlite"
        # Must not contain credentials.
        assert "password_hash" not in r.text
        assert "token" not in r.text
