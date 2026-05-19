import base64

import bcrypt
import yaml
from fastapi.testclient import TestClient

import backend.main as app_module
from backend.config.config_loader import load_config, set_config_for_testing


def _cfg_yaml(tmp_path) -> str:
    pw_hash = bcrypt.hashpw(b"p", bcrypt.gensalt(rounds=4)).decode()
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
        "auth": {"enabled": True, "users": [{"username": "u", "password_hash": pw_hash}]},
    }
    p = tmp_path / "evalkit.config.yaml"
    p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return str(p)


def _auth_header():
    return {"Authorization": "Basic " + base64.b64encode(b"u:p").decode()}


def _valid_eval_body():
    return {
        "session_id": "s1",
        "message_id": "m1",
        "agent_name": "billy",
        "output_type": "text",
        "rubric": {"overall_rating": 4, "accuracy": 4, "helpfulness": 4, "tone": 4},
        "label": "good",
        "remarks": "",
        "original_agent_output": {"text": "hello"},
        "ideal_response": "better hello",
        "eval_sets": ["set-a"],
    }


def test_create_and_patch_eval(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALKIT_CONFIG", _cfg_yaml(tmp_path))
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.post("/api/evals", json=_valid_eval_body(), headers=_auth_header())
        assert r.status_code == 201
        saved = r.json()
        assert saved["reviewer_id"] == "u"

        # Attempt to mutate immutable field reviewer_id.
        r2 = c.patch(
            f"/api/evals/{saved['id']}",
            json={"label": "bad", "ideal_response": "new"},
            headers=_auth_header(),
        )
        assert r2.status_code == 200
        assert r2.json()["label"] == "bad"
        assert r2.json()["reviewer_id"] == "u"


def test_create_eval_rejects_wrong_rubric_shape(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALKIT_CONFIG", _cfg_yaml(tmp_path))
    set_config_for_testing(load_config())
    app = app_module.create_app()
    bad = _valid_eval_body()
    bad["output_type"] = "image_2d"  # text rubric for image output → 422
    with TestClient(app) as c:
        r = c.post("/api/evals", json=bad, headers=_auth_header())
        assert r.status_code == 422


def test_create_eval_requires_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALKIT_CONFIG", _cfg_yaml(tmp_path))
    set_config_for_testing(load_config())
    app = app_module.create_app()
    with TestClient(app) as c:
        r = c.post("/api/evals", json=_valid_eval_body())
        assert r.status_code == 401
