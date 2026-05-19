from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Optional


class StorageAdapter(ABC):
    """Abstract contract implemented by SQLiteStorageAdapter and PostgresStorageAdapter."""

    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def create_entry(self, entry: dict) -> dict: ...

    @abstractmethod
    async def update_entry(self, entry_id: str, patch: dict) -> Optional[dict]: ...

    @abstractmethod
    async def get_entry(self, entry_id: str) -> Optional[dict]: ...

    @abstractmethod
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
    ) -> tuple[list[dict], int]: ...

    @abstractmethod
    async def list_eval_sets(self) -> list[dict]: ...

    @abstractmethod
    async def export_set(self, name: str) -> AsyncIterator[dict]: ...

    @abstractmethod
    async def close(self) -> None: ...

    # Helper used by both adapters and tests.
    @staticmethod
    def _now_iso() -> str:
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
