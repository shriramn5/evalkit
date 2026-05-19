import bcrypt
import pytest
import yaml

from backend.config.config_loader import ConfigError, load_config


def _hash(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=4)).decode()


def _valid_cfg():
    return {
        "platform": {
            "name": "Test",
            "base_url": "https://example.com",
            "auth": {"type": "bearer", "token": "tok"},
            "pagination": {"type": "page"},
            "endpoints": {"messages": "/m", "attachments_allowlist": []},
            "schema_map": {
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
        },
        "auth": {"enabled": True, "users": [{"username": "u", "password_hash": _hash("p")}]},
    }


def test_load_config_happy(tmp_path):
    path = tmp_path / "evalkit.config.yaml"
    path.write_text(yaml.safe_dump(_valid_cfg()), encoding="utf-8")
    cfg = load_config(path)
    assert cfg.platform.name == "Test"
    assert cfg.auth.enabled is True


def test_load_config_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nope.yaml")


def test_load_config_bad_field(tmp_path):
    bad = _valid_cfg()
    del bad["platform"]["base_url"]
    path = tmp_path / "evalkit.config.yaml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(ConfigError) as excinfo:
        load_config(path)
    assert "platform.base_url" in str(excinfo.value)


def test_auth_enabled_requires_users(tmp_path):
    bad = _valid_cfg()
    bad["auth"]["users"] = []
    path = tmp_path / "evalkit.config.yaml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_llm_enabled_requires_provider_block(tmp_path):
    bad = _valid_cfg()
    bad["llm"] = {"enabled": True, "provider": "openai"}
    path = tmp_path / "evalkit.config.yaml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)
