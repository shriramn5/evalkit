from dataclasses import dataclass
from typing import Any, Optional

import httpx

from ..config.models import (
    ApiKeyAuth,
    BasicPlatformAuth,
    BearerAuth,
    CookieAuth,
    CursorPagination,
    EnrichmentJoin,
    NextUrlPagination,
    OffsetPagination,
    PagePagination,
    PlatformConfig,
)


class AdapterError(RuntimeError):
    def __init__(self, message: str, *, config_field: str) -> None:
        super().__init__(message)
        self.config_field = config_field


@dataclass
class PlatformPage:
    raw_messages: list[dict]
    total_count: Optional[int]
    page: int
    page_size: int


def _auth_headers(cfg: PlatformConfig) -> tuple[dict[str, str], Optional[tuple[str, str]], dict[str, str]]:
    """Returns (headers, basic_auth_tuple_or_none, cookies)."""
    headers: dict[str, str] = {}
    basic: Optional[tuple[str, str]] = None
    cookies: dict[str, str] = {}
    a = cfg.auth
    if isinstance(a, BearerAuth):
        headers["Authorization"] = f"Bearer {a.token}"
    elif isinstance(a, ApiKeyAuth):
        headers[a.header_name] = a.value
    elif isinstance(a, BasicPlatformAuth):
        basic = (a.username, a.password)
    elif isinstance(a, CookieAuth):
        cookies[a.name] = a.value
    return headers, basic, cookies


def _extract(obj: Any, path: str) -> Any:
    cur = obj
    for p in path.split("."):
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return None
    return cur


class PlatformAdapter:
    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        headers, basic, cookies = _auth_headers(cfg)
        self._client = httpx.AsyncClient(
            base_url=cfg.base_url,
            timeout=httpx.Timeout(30.0, connect=10.0),
            headers=headers,
            cookies=cookies,
            auth=httpx.BasicAuth(*basic) if basic else None,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_page(
        self,
        *,
        page: int = 1,
        page_size: Optional[int] = None,
        cursor: Optional[str] = None,
        filters: Optional[dict[str, str]] = None,
    ) -> PlatformPage:
        p = self._cfg.pagination
        params: dict[str, Any] = dict(filters or {})
        url = self._cfg.endpoints.messages
        effective_page_size = page_size or p.page_size

        if isinstance(p, PagePagination):
            params[p.page_param] = page
            params[p.page_size_param] = effective_page_size
        elif isinstance(p, OffsetPagination):
            params[p.offset_param] = max(0, (page - 1) * effective_page_size)
            params[p.limit_param] = effective_page_size
        elif isinstance(p, CursorPagination):
            if cursor:
                params[p.cursor_param] = cursor
            if p.page_size_param:
                params[p.page_size_param] = effective_page_size
        elif isinstance(p, NextUrlPagination):
            if cursor:
                url = cursor
            if p.page_size_param:
                params[p.page_size_param] = effective_page_size

        try:
            resp = await self._client.get(url, params=params)
        except httpx.TimeoutException as e:
            raise AdapterError(
                f"Timeout calling platform messages endpoint: {e}",
                config_field="platform.base_url",
            ) from e
        except httpx.HTTPError as e:
            raise AdapterError(
                f"HTTP error calling platform messages endpoint: {e}",
                config_field="platform.base_url",
            ) from e
        if resp.status_code >= 400:
            raise AdapterError(
                f"Platform returned HTTP {resp.status_code} for {url}",
                config_field="platform.endpoints.messages",
            )
        try:
            body = resp.json()
        except ValueError as e:
            raise AdapterError(
                "Platform response was not valid JSON", config_field="platform.endpoints.messages"
            ) from e

        messages = body if isinstance(body, list) else body.get("messages") or body.get("data") or []
        if not isinstance(messages, list):
            raise AdapterError(
                "Platform messages response must be a list or contain a 'messages'/'data' array",
                config_field="platform.endpoints.messages",
            )
        total = None
        if isinstance(body, dict) and getattr(p, "total_count_path", None):
            total = _extract(body, p.total_count_path)
            if not isinstance(total, int):
                total = None
        return PlatformPage(
            raw_messages=messages,
            total_count=total,
            page=page,
            page_size=effective_page_size,
        )

    async def enrich(self, raw_messages: list[dict], joins: list[EnrichmentJoin]) -> list[dict]:
        """Applies configured enrichment joins in sequence. Returns messages mutated in place."""
        for join in joins:
            for msg in raw_messages:
                key_val = _extract(msg, join.join_on)
                if key_val is None:
                    continue
                path = join.endpoint.format(**{join.key_field: key_val})
                try:
                    resp = await self._client.get(path)
                    if resp.status_code >= 400:
                        raise httpx.HTTPError(f"HTTP {resp.status_code}")
                    payload = resp.json()
                except (httpx.HTTPError, ValueError):
                    if join.on_failure == "warn":
                        msg.setdefault("_enrichment_warnings", []).append(join.name)
                    continue
                msg.setdefault("enrichment", {})[join.name] = payload
        return raw_messages
