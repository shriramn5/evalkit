from backend.adapters.schema_mapper import map_messages
from backend.config.models import SchemaMap


def _mk(schema: dict) -> SchemaMap:
    return SchemaMap.model_validate(schema)


def test_platform_a_flat_shape_literal_text():
    schema = _mk(
        {
            "id": "id",
            "session_id": "session_id",
            "user_id": "user_id",
            "agent_name": "agent",
            "timestamp": "ts",
            "user_input": "prompt",
            "agent_output": "response",
            "output_type": {"literal": "text"},
            "metadata_passthrough": True,
        }
    )
    raw = [
        {
            "id": "m1",
            "session_id": "s1",
            "user_id": "u1",
            "agent": "billy",
            "ts": "2026-05-11T10:00:00Z",
            "prompt": "hi",
            "response": {"text": "hello"},
            "extra": {"billing": "x"},
        }
    ]
    out = map_messages(raw, schema)
    assert len(out.messages) == 1
    m = out.messages[0]
    assert m["id"] == "m1"
    assert m["output_type"] == "text"
    assert m["metadata"] == {"extra": {"billing": "x"}}


def test_platform_b_nested_shape_inferred_output_type():
    schema = _mk(
        {
            "id": "id",
            "session_id": "conversation.id",
            "user_id": "user.id",
            "agent_name": "agent.name",
            "timestamp": "created_at",
            "user_input": "input.text",
            "agent_output": "output",
            "output_type": {
                "infer_from": "output.kind",
                "mapping": {"text": "text", "image": "image_2d", "model_3d": "model_3d"},
            },
            "metadata_passthrough": True,
        }
    )
    raw = [
        {
            "id": "m2",
            "conversation": {"id": "s2"},
            "user": {"id": "u2"},
            "agent": {"name": "modeler"},
            "created_at": "2026-05-11T11:00:00Z",
            "input": {"text": "make a mug"},
            "output": {"kind": "model_3d", "model_url": "https://cdn/m.glb"},
        }
    ]
    out = map_messages(raw, schema)
    assert len(out.messages) == 1
    assert out.messages[0]["output_type"] == "model_3d"


def test_platform_c_image_with_attachments_and_skip():
    schema = _mk(
        {
            "id": "message_id",
            "session_id": "thread_id",
            "user_id": "author",
            "agent_name": "bot",
            "timestamp": "time",
            "user_input": "q",
            "agent_output": "a",
            "output_type": {
                "infer_from": "a.type",
                "mapping": {"img": "image_2d", "txt": "text"},
            },
            "attachments": "files",
            "metadata_passthrough": False,
        }
    )
    raw = [
        {
            "message_id": "m3",
            "thread_id": "t3",
            "author": "u3",
            "bot": "art",
            "time": "2026-05-11T12:00:00Z",
            "q": "draw cat",
            "a": {"type": "img", "image_url": "https://cdn/cat.png"},
            "files": [{"kind": "image", "url": "https://cdn/cat.png"}],
        },
        # missing required agent_name → should be skipped
        {
            "message_id": "m4",
            "thread_id": "t3",
            "author": "u3",
            "time": "2026-05-11T12:01:00Z",
            "q": "x",
            "a": {"type": "txt"},
            "files": [],
        },
    ]
    out = map_messages(raw, schema)
    assert len(out.messages) == 1
    assert out.messages[0]["output_type"] == "image_2d"
    assert out.messages[0]["attachments"][0]["url"].startswith("https://cdn/")
    # skip summary warning emitted
    assert any(w.code == "schema_skip" for w in out.warnings)
