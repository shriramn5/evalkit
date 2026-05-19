import json
import uuid
from pathlib import Path
from typing import AsyncIterator, Optional

import aiosqlite

from .base import StorageAdapter


SCHEMA = """
CREATE TABLE IF NOT EXISTS eval_entries (
    id       TEXT PRIMARY KEY,
    document TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_metadata (
    id          TEXT PRIMARY KEY REFERENCES eval_entries(id) ON DELETE CASCADE,
    session_id  TEXT NOT NULL,
    message_id  TEXT NOT NULL,
    agent_name  TEXT NOT NULL,
    output_type TEXT NOT NULL,
    label       TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    eval_sets   TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_meta_session   ON eval_metadata(session_id);
CREATE INDEX IF NOT EXISTS idx_meta_message   ON eval_metadata(message_id);
CREATE INDEX IF NOT EXISTS idx_meta_agent     ON eval_metadata(agent_name);
CREATE INDEX IF NOT EXISTS idx_meta_label     ON eval_metadata(label);
CREATE INDEX IF NOT EXISTS idx_meta_reviewer  ON eval_metadata(reviewer_id);
CREATE INDEX IF NOT EXISTS idx_meta_created   ON eval_metadata(created_at);

-- 002: check results cache (deterministic + LLM-judge).
CREATE TABLE IF NOT EXISTS check_results (
    message_id   TEXT NOT NULL,
    check_id     TEXT NOT NULL,
    config_hash  TEXT NOT NULL,
    status       TEXT NOT NULL,
    score        INTEGER,
    rationale    TEXT NOT NULL,
    duration_ms  INTEGER NOT NULL,
    produced_at  TEXT NOT NULL,
    PRIMARY KEY (message_id, check_id, config_hash)
);

CREATE INDEX IF NOT EXISTS idx_check_results_by_message ON check_results(message_id);
CREATE INDEX IF NOT EXISTS idx_check_results_status     ON check_results(status);

-- 002: datasets (replaces eval_sets for new curation work).
CREATE TABLE IF NOT EXISTS datasets (
    id             TEXT PRIMARY KEY,
    message_id     TEXT NOT NULL,
    session_id     TEXT,
    agent_name     TEXT,
    document       TEXT NOT NULL,
    dataset_names  TEXT NOT NULL,
    reviewer_id    TEXT NOT NULL,
    label          TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    deleted_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_datasets_message  ON datasets(message_id);
CREATE INDEX IF NOT EXISTS idx_datasets_names    ON datasets(dataset_names);
CREATE INDEX IF NOT EXISTS idx_datasets_reviewer ON datasets(reviewer_id);

-- 004: Eval Playbook — durable per-agent learned wisdom.
CREATE TABLE IF NOT EXISTS playbook_entries (
    id                       TEXT PRIMARY KEY,
    agent_name               TEXT NOT NULL,
    rationale                TEXT NOT NULL,
    source_eval_entry_id     TEXT,
    confidence               TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
    model_version_observed   TEXT,
    created_by               TEXT NOT NULL,
    created_at               TEXT NOT NULL,
    updated_at               TEXT NOT NULL,
    archived_at              TEXT
);
CREATE INDEX IF NOT EXISTS idx_playbook_agent    ON playbook_entries(agent_name);
CREATE INDEX IF NOT EXISTS idx_playbook_archived ON playbook_entries(archived_at);

-- 005: prompt suggestions — per-agent system-prompt diff candidates produced
-- by the Generate Insights endpoint. Reviewers explicitly accept/reject; the
-- backend never ships a suggestion to a live agent.
CREATE TABLE IF NOT EXISTS prompt_suggestions (
    id                  TEXT PRIMARY KEY,
    agent_name          TEXT NOT NULL,
    source_eval_entry_id TEXT,
    rationale           TEXT NOT NULL,
    suggested_diff      TEXT NOT NULL,
    confidence          TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
    status              TEXT NOT NULL CHECK(status IN ('proposed','accepted','rejected','archived')) DEFAULT 'proposed',
    created_by          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_prompt_sugg_agent  ON prompt_suggestions(agent_name);
CREATE INDEX IF NOT EXISTS idx_prompt_sugg_status ON prompt_suggestions(status);
"""


# 003 additive migration. Run idempotently on every startup.
# aiosqlite raises OperationalError when ALTER TABLE adds a duplicate column;
# we swallow it because the column is already there.
SCHEMA_MIGRATIONS_003 = [
    "ALTER TABLE datasets ADD COLUMN case_type TEXT DEFAULT 'typical'",
    "CREATE INDEX IF NOT EXISTS idx_datasets_case_type ON datasets(case_type)",
]

# 005 additive migration. Column may already exist on upgraded DBs; aiosqlite
# raises OperationalError for duplicate columns and that's swallowed below.
def _empty_agent(name: str) -> dict:
    return {
        "agent_name": name,
        "playbook_active": 0,
        "playbook_total": 0,
        "prompt_proposed": 0,
        "prompt_total": 0,
    }


SCHEMA_MIGRATIONS_005 = [
    "ALTER TABLE datasets ADD COLUMN agent_type TEXT",
    "CREATE INDEX IF NOT EXISTS idx_datasets_agent_type ON datasets(agent_type)",
    # 005 refactor: cache judge side-effects so the second click (cache hit)
    # still returns pillar_scores_draft, suggested_trajectory, etc.
    "ALTER TABLE check_results ADD COLUMN side_effect TEXT",
]


class SQLiteStorageAdapter(StorageAdapter):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: Optional[aiosqlite.Connection] = None

    async def initialize(self) -> None:
        parent = Path(self._db_path).parent
        parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self._db_path)
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.executescript(SCHEMA)
        # 003 additive migrations: ALTER TABLE statements that fail on duplicate
        # column are expected. CREATE INDEX IF NOT EXISTS is naturally idempotent.
        import aiosqlite as _aiosqlite  # local alias keeps top-level imports tidy
        for stmt in SCHEMA_MIGRATIONS_003 + SCHEMA_MIGRATIONS_005:
            try:
                await self._conn.execute(stmt)
            except _aiosqlite.OperationalError:
                # column already exists; nothing to do
                pass
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def create_entry(self, entry: dict) -> dict:
        assert self._conn is not None
        now = self._now_iso()
        saved = {
            **entry,
            "id": entry.get("id") or str(uuid.uuid4()),
            "schema_version": entry.get("schema_version", 1),
            "created_at": now,
            "updated_at": now,
        }
        await self._conn.execute(
            "INSERT INTO eval_entries (id, document) VALUES (?, ?)",
            (saved["id"], json.dumps(saved)),
        )
        await self._conn.execute(
            """INSERT INTO eval_metadata
               (id, session_id, message_id, agent_name, output_type, label,
                reviewer_id, eval_sets, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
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
            ),
        )
        await self._conn.commit()
        return saved

    async def update_entry(self, entry_id: str, patch: dict) -> Optional[dict]:
        assert self._conn is not None
        existing = await self.get_entry(entry_id)
        if existing is None:
            return None
        immutable = {"id", "schema_version", "reviewer_id", "created_at"}
        merged = {**existing, **{k: v for k, v in patch.items() if k not in immutable}}
        merged["updated_at"] = self._now_iso()
        await self._conn.execute(
            "UPDATE eval_entries SET document = ? WHERE id = ?",
            (json.dumps(merged), entry_id),
        )
        await self._conn.execute(
            """UPDATE eval_metadata
               SET agent_name=?, output_type=?, label=?, eval_sets=?, updated_at=?
               WHERE id=?""",
            (
                merged["agent_name"],
                merged["output_type"],
                merged["label"],
                json.dumps(merged.get("eval_sets", [])),
                merged["updated_at"],
                entry_id,
            ),
        )
        await self._conn.commit()
        return merged

    async def get_entry(self, entry_id: str) -> Optional[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT document FROM eval_entries WHERE id = ?", (entry_id,)
        ) as cur:
            row = await cur.fetchone()
            if row is None:
                return None
            return json.loads(row[0])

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
        assert self._conn is not None
        where: list[str] = []
        args: list = []
        if session_id:
            where.append("session_id = ?")
            args.append(session_id)
        if message_id:
            where.append("message_id = ?")
            args.append(message_id)
        if agent_name:
            where.append("agent_name = ?")
            args.append(agent_name)
        if label:
            where.append("label = ?")
            args.append(label)
        if reviewer_id:
            where.append("reviewer_id = ?")
            args.append(reviewer_id)
        if eval_set:
            where.append("eval_sets LIKE ?")
            args.append(f'%"{eval_set}"%')
        if date_from:
            where.append("created_at >= ?")
            args.append(date_from)
        if date_to:
            where.append("created_at <= ?")
            args.append(date_to)
        clause = f"WHERE {' AND '.join(where)}" if where else ""

        async with self._conn.execute(
            f"SELECT COUNT(*) FROM eval_metadata {clause}", args
        ) as cur:
            (total,) = await cur.fetchone()

        offset = max(0, (page - 1) * page_size)
        async with self._conn.execute(
            f"""SELECT e.document FROM eval_entries e
                JOIN eval_metadata m ON m.id = e.id
                {clause}
                ORDER BY m.created_at DESC
                LIMIT ? OFFSET ?""",
            (*args, page_size, offset),
        ) as cur:
            rows = await cur.fetchall()
        return [json.loads(r[0]) for r in rows], int(total)

    async def list_eval_sets(self) -> list[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT eval_sets, updated_at FROM eval_metadata"
        ) as cur:
            rows = await cur.fetchall()
        agg: dict[str, dict] = {}
        for es_json, updated_at in rows:
            try:
                names = json.loads(es_json) or []
            except json.JSONDecodeError:
                names = []
            for n in names:
                a = agg.setdefault(n, {"name": n, "entry_count": 0, "updated_at": updated_at})
                a["entry_count"] += 1
                if updated_at > a["updated_at"]:
                    a["updated_at"] = updated_at
        return sorted(agg.values(), key=lambda a: a["name"])

    async def export_set(self, name: str) -> AsyncIterator[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            """SELECT e.document FROM eval_entries e
               JOIN eval_metadata m ON m.id = e.id
               WHERE m.eval_sets LIKE ?
               ORDER BY m.created_at ASC""",
            (f'%"{name}"%',),
        ) as cur:
            async for row in cur:
                yield json.loads(row[0])

    # --- 002: check-result cache ----------------------------------------

    async def upsert_check_result(self, result: dict) -> None:
        assert self._conn is not None
        side_effect = result.get("side_effect")
        side_effect_json = json.dumps(side_effect) if side_effect is not None else None
        await self._conn.execute(
            """INSERT INTO check_results
               (message_id, check_id, config_hash, status, score, rationale,
                duration_ms, produced_at, side_effect)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(message_id, check_id, config_hash) DO UPDATE SET
                 status=excluded.status,
                 score=excluded.score,
                 rationale=excluded.rationale,
                 duration_ms=excluded.duration_ms,
                 produced_at=excluded.produced_at,
                 side_effect=excluded.side_effect""",
            (
                result["message_id"],
                result["check_id"],
                result["config_hash"],
                result["status"],
                result.get("score"),
                result["rationale"],
                result["duration_ms"],
                result["produced_at"],
                side_effect_json,
            ),
        )
        await self._conn.commit()

    async def list_check_results(
        self,
        *,
        message_ids: Optional[list[str]] = None,
        check_ids: Optional[list[str]] = None,
    ) -> list[dict]:
        assert self._conn is not None
        where: list[str] = []
        args: list = []
        if message_ids:
            placeholders = ",".join(["?"] * len(message_ids))
            where.append(f"message_id IN ({placeholders})")
            args.extend(message_ids)
        if check_ids:
            placeholders = ",".join(["?"] * len(check_ids))
            where.append(f"check_id IN ({placeholders})")
            args.extend(check_ids)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        async with self._conn.execute(
            f"""SELECT message_id, check_id, config_hash, status, score,
                       rationale, duration_ms, produced_at
                  FROM check_results {clause}""",
            args,
        ) as cur:
            rows = await cur.fetchall()
        return [
            {
                "message_id": r[0],
                "check_id": r[1],
                "config_hash": r[2],
                "status": r[3],
                "score": r[4],
                "rationale": r[5],
                "duration_ms": r[6],
                "produced_at": r[7],
            }
            for r in rows
        ]

    async def get_cached_check_result(
        self, message_id: str, check_id: str, config_hash: str
    ) -> Optional[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            """SELECT message_id, check_id, config_hash, status, score,
                       rationale, duration_ms, produced_at, side_effect
                  FROM check_results
                 WHERE message_id=? AND check_id=? AND config_hash=?""",
            (message_id, check_id, config_hash),
        ) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        side_effect = None
        if row[8]:
            try:
                side_effect = json.loads(row[8])
            except json.JSONDecodeError:
                side_effect = None
        return {
            "message_id": row[0],
            "check_id": row[1],
            "config_hash": row[2],
            "status": row[3],
            "score": row[4],
            "rationale": row[5],
            "duration_ms": row[6],
            "produced_at": row[7],
            "side_effect": side_effect,
        }

    # --- 002: datasets --------------------------------------------------

    async def create_dataset_entry(self, entry: dict) -> dict:
        assert self._conn is not None
        now = self._now_iso()
        saved = {
            **entry,
            "id": entry.get("id") or str(uuid.uuid4()),
            "schema_version": entry.get("schema_version", 3),
            "case_type": entry.get("case_type", "typical"),
            "created_at": now,
            "updated_at": now,
        }
        await self._conn.execute(
            """INSERT INTO datasets
               (id, message_id, session_id, agent_name, document, dataset_names,
                reviewer_id, label, case_type, agent_type, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                saved["id"],
                saved["message_id"],
                saved.get("session_id"),
                saved.get("agent_name"),
                json.dumps(saved),
                json.dumps(saved.get("dataset_names", [])),
                saved["reviewer_id"],
                saved.get("reviewer", {}).get("label"),
                saved["case_type"],
                saved.get("agent_type"),
                saved["created_at"],
                saved["updated_at"],
            ),
        )
        await self._conn.commit()
        return saved

    async def list_dataset_entries(
        self,
        *,
        name: Optional[str] = None,
        agent_name: Optional[str] = None,
        label: Optional[str] = None,
        case_type: Optional[str] = None,
        agent_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[dict], int]:
        assert self._conn is not None
        where: list[str] = ["deleted_at IS NULL"]
        args: list = []
        if name:
            where.append("dataset_names LIKE ?")
            args.append(f'%"{name}"%')
        if agent_name:
            where.append("agent_name = ?")
            args.append(agent_name)
        if label:
            where.append("label = ?")
            args.append(label)
        if case_type:
            where.append("case_type = ?")
            args.append(case_type)
        if agent_type:
            where.append("agent_type = ?")
            args.append(agent_type)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        async with self._conn.execute(
            f"SELECT COUNT(*) FROM datasets {clause}", args
        ) as cur:
            (total,) = await cur.fetchone()
        offset = max(0, (page - 1) * page_size)
        async with self._conn.execute(
            f"""SELECT document FROM datasets {clause}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?""",
            (*args, page_size, offset),
        ) as cur:
            rows = await cur.fetchall()
        return [json.loads(r[0]) for r in rows], int(total)

    async def list_datasets(self) -> list[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT dataset_names, updated_at FROM datasets WHERE deleted_at IS NULL"
        ) as cur:
            rows = await cur.fetchall()
        agg: dict[str, dict] = {}
        for names_json, updated_at in rows:
            try:
                names = json.loads(names_json) or []
            except json.JSONDecodeError:
                names = []
            for n in names:
                a = agg.setdefault(n, {"name": n, "entry_count": 0, "updated_at": updated_at})
                a["entry_count"] += 1
                if updated_at > a["updated_at"]:
                    a["updated_at"] = updated_at
        return sorted(agg.values(), key=lambda a: a["name"])

    async def export_dataset(self, name: str) -> AsyncIterator[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            """SELECT document FROM datasets
                WHERE deleted_at IS NULL AND dataset_names LIKE ?
                ORDER BY created_at ASC""",
            (f'%"{name}"%',),
        ) as cur:
            async for row in cur:
                yield json.loads(row[0])

    # --- 003: single-entry CRUD -----------------------------------------

    async def get_dataset_entry(
        self, entry_id: str, *, include_deleted: bool = False
    ) -> Optional[dict]:
        assert self._conn is not None
        clause = "" if include_deleted else " AND deleted_at IS NULL"
        async with self._conn.execute(
            f"SELECT document FROM datasets WHERE id = ?{clause}",
            (entry_id,),
        ) as cur:
            row = await cur.fetchone()
        return json.loads(row[0]) if row else None

    async def update_dataset_entry(self, entry_id: str, patch: dict) -> dict:
        """Merge `patch` into the stored document and persist. Updates `updated_at`."""
        assert self._conn is not None
        existing = await self.get_dataset_entry(entry_id)
        if existing is None:
            raise KeyError(entry_id)
        # Shallow merge at top level; nested dicts (captured, reviewer, llm_suggestion)
        # are replaced wholesale per the contract.
        merged = {**existing, **patch}
        merged["updated_at"] = self._now_iso()
        # Keep the explicit columns in sync with whatever moved.
        await self._conn.execute(
            """UPDATE datasets
               SET document = ?,
                   session_id = ?,
                   agent_name = ?,
                   dataset_names = ?,
                   label = ?,
                   case_type = ?,
                   agent_type = ?,
                   updated_at = ?
               WHERE id = ?""",
            (
                json.dumps(merged),
                merged.get("session_id"),
                merged.get("agent_name"),
                json.dumps(merged.get("dataset_names", [])),
                (merged.get("reviewer") or {}).get("label"),
                merged.get("case_type", "typical"),
                merged.get("agent_type"),
                merged["updated_at"],
                entry_id,
            ),
        )
        await self._conn.commit()
        return merged

    async def soft_delete_dataset_entry(self, entry_id: str) -> None:
        assert self._conn is not None
        now = self._now_iso()
        await self._conn.execute(
            "UPDATE datasets SET deleted_at = ?, updated_at = ? WHERE id = ?",
            (now, now, entry_id),
        )
        await self._conn.commit()

    # --- 004: Eval Playbook ---------------------------------------------

    async def create_playbook_entry(self, entry: dict) -> dict:
        assert self._conn is not None
        now = self._now_iso()
        saved = {
            **entry,
            "id": entry.get("id") or str(uuid.uuid4()),
            "confidence": entry.get("confidence") or "medium",
            "created_at": now,
            "updated_at": now,
            "archived_at": None,
        }
        await self._conn.execute(
            """INSERT INTO playbook_entries
               (id, agent_name, rationale, source_eval_entry_id, confidence,
                model_version_observed, created_by, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                saved["id"],
                saved["agent_name"],
                saved["rationale"],
                saved.get("source_eval_entry_id"),
                saved["confidence"],
                saved.get("model_version_observed"),
                saved["created_by"],
                saved["created_at"],
                saved["updated_at"],
            ),
        )
        await self._conn.commit()
        return saved

    async def list_playbook_entries(
        self,
        *,
        agent_name: str,
        include_archived: bool = False,
        limit: int = 100,
    ) -> tuple[list[dict], int]:
        assert self._conn is not None
        where = ["agent_name = ?"]
        args: list = [agent_name]
        if not include_archived:
            where.append("archived_at IS NULL")
        clause = " WHERE " + " AND ".join(where)
        async with self._conn.execute(
            f"SELECT COUNT(*) FROM playbook_entries{clause}", args
        ) as cur:
            (total,) = await cur.fetchone()
        async with self._conn.execute(
            f"""SELECT id, agent_name, rationale, source_eval_entry_id, confidence,
                       model_version_observed, created_by, created_at, updated_at, archived_at
                  FROM playbook_entries{clause}
                  ORDER BY
                    CASE confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 WHEN 'low' THEN 2 END ASC,
                    created_at DESC
                  LIMIT ?""",
            (*args, limit),
        ) as cur:
            rows = await cur.fetchall()
        cols = [
            "id", "agent_name", "rationale", "source_eval_entry_id", "confidence",
            "model_version_observed", "created_by", "created_at", "updated_at", "archived_at",
        ]
        return [dict(zip(cols, r)) for r in rows], int(total)

    async def get_playbook_entry(self, entry_id: str) -> Optional[dict]:
        assert self._conn is not None
        async with self._conn.execute(
            """SELECT id, agent_name, rationale, source_eval_entry_id, confidence,
                       model_version_observed, created_by, created_at, updated_at, archived_at
                  FROM playbook_entries WHERE id = ?""",
            (entry_id,),
        ) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        cols = [
            "id", "agent_name", "rationale", "source_eval_entry_id", "confidence",
            "model_version_observed", "created_by", "created_at", "updated_at", "archived_at",
        ]
        return dict(zip(cols, row))

    async def update_playbook_entry(self, entry_id: str, patch: dict) -> Optional[dict]:
        assert self._conn is not None
        existing = await self.get_playbook_entry(entry_id)
        if existing is None:
            return None
        # agent_name is immutable
        merged = {**existing, **{k: v for k, v in patch.items() if k != "agent_name"}}
        merged["updated_at"] = self._now_iso()
        await self._conn.execute(
            """UPDATE playbook_entries
               SET rationale = ?, confidence = ?, model_version_observed = ?,
                   updated_at = ?
               WHERE id = ?""",
            (
                merged["rationale"],
                merged["confidence"],
                merged.get("model_version_observed"),
                merged["updated_at"],
                entry_id,
            ),
        )
        await self._conn.commit()
        return merged

    async def summarize_agents(self) -> list[dict]:
        """Return one row per agent_name that has any playbook entry OR any
        prompt suggestion. Used by the Playbook + Agents pages to render
        clickable chips so reviewers don't have to remember the agent name."""
        assert self._conn is not None
        async with self._conn.execute(
            """SELECT agent_name,
                      SUM(CASE WHEN archived_at IS NULL THEN 1 ELSE 0 END) AS active,
                      COUNT(*) AS total
                 FROM playbook_entries
                 GROUP BY agent_name"""
        ) as cur:
            pb_rows = await cur.fetchall()
        async with self._conn.execute(
            """SELECT agent_name, status, COUNT(*) AS n
                 FROM prompt_suggestions
                 GROUP BY agent_name, status"""
        ) as cur:
            ps_rows = await cur.fetchall()

        agents: dict[str, dict] = {}
        for name, active, total in pb_rows:
            agents.setdefault(name, _empty_agent(name))
            agents[name]["playbook_active"] = int(active or 0)
            agents[name]["playbook_total"] = int(total or 0)
        for name, status, n in ps_rows:
            agents.setdefault(name, _empty_agent(name))
            agents[name]["prompt_total"] += int(n or 0)
            if status == "proposed":
                agents[name]["prompt_proposed"] = int(n or 0)
        return sorted(agents.values(), key=lambda a: a["agent_name"])

    async def archive_playbook_entry(self, entry_id: str) -> bool:
        assert self._conn is not None
        now = self._now_iso()
        cur = await self._conn.execute(
            "UPDATE playbook_entries SET archived_at = ?, updated_at = ? WHERE id = ?",
            (now, now, entry_id),
        )
        rc = cur.rowcount
        await cur.close()
        await self._conn.commit()
        return rc > 0

    # --- 005: prompt suggestions ----------------------------------------

    _PROMPT_COLS = [
        "id", "agent_name", "source_eval_entry_id", "rationale", "suggested_diff",
        "confidence", "status", "created_by", "created_at", "updated_at",
    ]

    async def create_prompt_suggestion(self, entry: dict) -> dict:
        assert self._conn is not None
        now = self._now_iso()
        saved = {
            **entry,
            "id": entry.get("id") or str(uuid.uuid4()),
            "confidence": entry.get("confidence") or "medium",
            "status": entry.get("status") or "proposed",
            "created_at": now,
            "updated_at": now,
        }
        await self._conn.execute(
            """INSERT INTO prompt_suggestions
               (id, agent_name, source_eval_entry_id, rationale, suggested_diff,
                confidence, status, created_by, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            tuple(saved.get(c) for c in self._PROMPT_COLS),
        )
        await self._conn.commit()
        return saved

    async def list_prompt_suggestions(
        self,
        *,
        agent_name: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> tuple[list[dict], int]:
        assert self._conn is not None
        where: list[str] = []
        args: list = []
        if agent_name:
            where.append("agent_name = ?")
            args.append(agent_name)
        if status:
            where.append("status = ?")
            args.append(status)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        async with self._conn.execute(
            f"SELECT COUNT(*) FROM prompt_suggestions{clause}", args
        ) as cur:
            (total,) = await cur.fetchone()
        cols_sql = ", ".join(self._PROMPT_COLS)
        async with self._conn.execute(
            f"""SELECT {cols_sql} FROM prompt_suggestions{clause}
                  ORDER BY created_at DESC LIMIT ?""",
            (*args, limit),
        ) as cur:
            rows = await cur.fetchall()
        return [dict(zip(self._PROMPT_COLS, r)) for r in rows], int(total)

    async def get_prompt_suggestion(self, entry_id: str) -> Optional[dict]:
        assert self._conn is not None
        cols_sql = ", ".join(self._PROMPT_COLS)
        async with self._conn.execute(
            f"SELECT {cols_sql} FROM prompt_suggestions WHERE id = ?",
            (entry_id,),
        ) as cur:
            row = await cur.fetchone()
        return dict(zip(self._PROMPT_COLS, row)) if row else None

    async def update_prompt_suggestion(
        self, entry_id: str, patch: dict
    ) -> Optional[dict]:
        assert self._conn is not None
        existing = await self.get_prompt_suggestion(entry_id)
        if existing is None:
            return None
        # agent_name + source_eval_entry_id + created_by are immutable
        immutable = {"agent_name", "source_eval_entry_id", "created_by", "id", "created_at"}
        merged = {**existing, **{k: v for k, v in patch.items() if k not in immutable}}
        merged["updated_at"] = self._now_iso()
        await self._conn.execute(
            """UPDATE prompt_suggestions
               SET rationale = ?, suggested_diff = ?, confidence = ?, status = ?,
                   updated_at = ?
               WHERE id = ?""",
            (
                merged["rationale"],
                merged["suggested_diff"],
                merged["confidence"],
                merged["status"],
                merged["updated_at"],
                entry_id,
            ),
        )
        await self._conn.commit()
        return merged
