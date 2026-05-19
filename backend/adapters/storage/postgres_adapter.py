import json
import uuid
from typing import AsyncIterator, Optional

import asyncpg

from .base import StorageAdapter


SCHEMA = """
CREATE TABLE IF NOT EXISTS eval_entries (
    id       TEXT PRIMARY KEY,
    document JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_metadata (
    id          TEXT PRIMARY KEY REFERENCES eval_entries(id) ON DELETE CASCADE,
    session_id  TEXT NOT NULL,
    message_id  TEXT NOT NULL,
    agent_name  TEXT NOT NULL,
    output_type TEXT NOT NULL,
    label       TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    eval_sets   JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_meta_session  ON eval_metadata(session_id);
CREATE INDEX IF NOT EXISTS idx_meta_message  ON eval_metadata(message_id);
CREATE INDEX IF NOT EXISTS idx_meta_agent    ON eval_metadata(agent_name);
CREATE INDEX IF NOT EXISTS idx_meta_label    ON eval_metadata(label);
CREATE INDEX IF NOT EXISTS idx_meta_reviewer ON eval_metadata(reviewer_id);
CREATE INDEX IF NOT EXISTS idx_meta_sets_gin ON eval_metadata USING GIN (eval_sets);
"""


class PostgresStorageAdapter(StorageAdapter):
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._pool: Optional[asyncpg.Pool] = None

    async def initialize(self) -> None:
        self._pool = await asyncpg.create_pool(self._dsn, min_size=1, max_size=5)
        async with self._pool.acquire() as conn:
            await conn.execute(SCHEMA)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def create_entry(self, entry: dict) -> dict:
        assert self._pool is not None
        now = self._now_iso()
        saved = {
            **entry,
            "id": entry.get("id") or str(uuid.uuid4()),
            "schema_version": entry.get("schema_version", 1),
            "created_at": now,
            "updated_at": now,
        }
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO eval_entries (id, document) VALUES ($1, $2::jsonb)",
                    saved["id"],
                    json.dumps(saved),
                )
                await conn.execute(
                    """INSERT INTO eval_metadata
                       (id, session_id, message_id, agent_name, output_type, label,
                        reviewer_id, eval_sets, created_at, updated_at)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,$10)""",
                    saved["id"],
                    saved["session_id"],
                    saved["message_id"],
                    saved["agent_name"],
                    saved["output_type"],
                    saved["label"],
                    saved["reviewer_id"],
                    json.dumps(saved.get("eval_sets", [])),
                    saved["created_at"],
                    saved["updated_at"],
                )
        return saved

    async def update_entry(self, entry_id: str, patch: dict) -> Optional[dict]:
        assert self._pool is not None
        existing = await self.get_entry(entry_id)
        if existing is None:
            return None
        immutable = {"id", "schema_version", "reviewer_id", "created_at"}
        merged = {**existing, **{k: v for k, v in patch.items() if k not in immutable}}
        merged["updated_at"] = self._now_iso()
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "UPDATE eval_entries SET document = $2::jsonb WHERE id = $1",
                    entry_id,
                    json.dumps(merged),
                )
                await conn.execute(
                    """UPDATE eval_metadata SET
                       agent_name=$2, output_type=$3, label=$4, eval_sets=$5::jsonb,
                       updated_at=$6 WHERE id=$1""",
                    entry_id,
                    merged["agent_name"],
                    merged["output_type"],
                    merged["label"],
                    json.dumps(merged.get("eval_sets", [])),
                    merged["updated_at"],
                )
        return merged

    async def get_entry(self, entry_id: str) -> Optional[dict]:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT document FROM eval_entries WHERE id = $1", entry_id
            )
        if row is None:
            return None
        doc = row["document"]
        return json.loads(doc) if isinstance(doc, str) else doc

    async def list_entries(
        self,
        *,
        session_id: Optional[str] = None,
        message_id: Optional[str] = None,
        agent_name: Optional[str] = None,
        label: Optional[str] = None,
        reviewer_id: Optional[str] = None,
        eval_set: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[dict], int]:
        assert self._pool is not None
        where: list[str] = []
        args: list = []

        def add(clause: str, val) -> None:
            args.append(val)
            where.append(clause.replace("$?", f"${len(args)}"))

        if session_id:
            add("session_id = $?", session_id)
        if message_id:
            add("message_id = $?", message_id)
        if agent_name:
            add("agent_name = $?", agent_name)
        if label:
            add("label = $?", label)
        if reviewer_id:
            add("reviewer_id = $?", reviewer_id)
        if eval_set:
            add("eval_sets @> $?::jsonb", json.dumps([eval_set]))
        if date_from:
            add("created_at >= $?", date_from)
        if date_to:
            add("created_at <= $?", date_to)
        clause = f"WHERE {' AND '.join(where)}" if where else ""

        async with self._pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM eval_metadata {clause}", *args
            )
            offset = max(0, (page - 1) * page_size)
            rows = await conn.fetch(
                f"""SELECT e.document FROM eval_entries e
                    JOIN eval_metadata m ON m.id = e.id
                    {clause}
                    ORDER BY m.created_at DESC
                    LIMIT ${len(args)+1} OFFSET ${len(args)+2}""",
                *args,
                page_size,
                offset,
            )
        out = []
        for r in rows:
            doc = r["document"]
            out.append(json.loads(doc) if isinstance(doc, str) else doc)
        return out, int(total)

    async def list_eval_sets(self) -> list[dict]:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT s AS name, COUNT(*) AS entry_count, MAX(updated_at) AS updated_at
                   FROM eval_metadata, jsonb_array_elements_text(eval_sets) s
                   GROUP BY s ORDER BY s"""
            )
        return [
            {"name": r["name"], "entry_count": int(r["entry_count"]), "updated_at": str(r["updated_at"])}
            for r in rows
        ]

    async def export_set(self, name: str) -> AsyncIterator[dict]:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                async for row in conn.cursor(
                    """SELECT e.document FROM eval_entries e
                       JOIN eval_metadata m ON m.id = e.id
                       WHERE m.eval_sets @> $1::jsonb
                       ORDER BY m.created_at ASC""",
                    json.dumps([name]),
                ):
                    doc = row["document"]
                    yield json.loads(doc) if isinstance(doc, str) else doc
