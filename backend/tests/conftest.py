import bcrypt
import pytest


def bcrypt_hash(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=4)).decode()


@pytest.fixture
def basic_platform_cfg_dict():
    return {
        "platform": {
            "name": "Test",
            "base_url": "https://example.com",
            "auth": {"type": "bearer", "token": "tok"},
            "pagination": {"type": "page", "page_param": "page", "page_size_param": "page_size"},
            "endpoints": {"messages": "/v1/messages", "attachments_allowlist": []},
            "schema_map": {
                "id": "id",
                "session_id": "conversation_id",
                "user_id": "user.id",
                "agent_name": "agent.name",
                "timestamp": "created_at",
                "user_input": "input.text",
                "agent_output": "output",
                "output_type": {"literal": "text"},
                "attachments": None,
                "metadata_passthrough": True,
            },
        },
        "storage": {"provider": "sqlite", "sqlite": {"path": ":memory:"}},
        "auth": {"enabled": True, "users": [{"username": "u", "password_hash": bcrypt_hash("p")}]},
    }
