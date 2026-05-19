import pytest

from backend.adapters.storage.sqlite_adapter import SQLiteStorageAdapter


@pytest.fixture
async def storage(tmp_path):
    s = SQLiteStorageAdapter(str(tmp_path / "t.db"))
    await s.initialize()
    try:
        yield s
    finally:
        await s.close()


def _entry(msg_id: str = "m1", label: str = "good", eval_sets: list[str] | None = None) -> dict:
    return {
        "session_id": "s1",
        "message_id": msg_id,
        "agent_name": "billy",
        "output_type": "text",
        "rubric": {"overall_rating": 4, "accuracy": 4, "helpfulness": 4, "tone": 4},
        "label": label,
        "remarks": "",
        "original_agent_output": {"text": "hello"},
        "ideal_response": "better hello",
        "eval_sets": eval_sets or ["set-a"],
        "reviewer_id": "reviewer",
    }


async def test_create_and_roundtrip(storage):
    saved = await storage.create_entry(_entry())
    got = await storage.get_entry(saved["id"])
    assert got["message_id"] == "m1"
    assert got["reviewer_id"] == "reviewer"


async def test_update_respects_immutable_fields(storage):
    saved = await storage.create_entry(_entry())
    merged = await storage.update_entry(
        saved["id"],
        {"label": "bad", "reviewer_id": "attacker", "created_at": "2000-01-01"},
    )
    assert merged["label"] == "bad"
    assert merged["reviewer_id"] == "reviewer"
    assert merged["created_at"] == saved["created_at"]


async def test_list_filter_and_eval_sets(storage):
    await storage.create_entry(_entry("m1", eval_sets=["set-a"]))
    await storage.create_entry(_entry("m2", eval_sets=["set-a", "set-b"]))
    await storage.create_entry(_entry("m3", label="bad", eval_sets=["set-b"]))

    _, total = await storage.list_entries(label="bad")
    assert total == 1
    _, total_set_a = await storage.list_entries(eval_set="set-a")
    assert total_set_a == 2
    sets = await storage.list_eval_sets()
    names = {s["name"]: s["entry_count"] for s in sets}
    assert names == {"set-a": 2, "set-b": 2}


async def test_export_set_iterator(storage):
    await storage.create_entry(_entry("m1", eval_sets=["set-a"]))
    await storage.create_entry(_entry("m2", eval_sets=["set-b"]))
    rows = [e async for e in storage.export_set("set-a")]
    assert len(rows) == 1
    assert rows[0]["message_id"] == "m1"
