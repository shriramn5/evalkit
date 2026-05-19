"""Normalize raw platform messages into 002-shape rows.

002 only requires three fields (message_id, user_input, agent_output). Legacy
001 fields (session_id, user_id, agent_name, timestamp, output_type,
attachments) are still pulled through when their mapping is declared — this
keeps 001 configs working without change — but rows are never rejected for
missing them.
"""

from dataclasses import dataclass
from typing import Any, Optional

from ..config.models import OutputTypeInfer, OutputTypeLiteral, SchemaMap


@dataclass
class MappingWarning:
    code: str
    message: str


@dataclass
class MappingResult:
    messages: list[dict]
    warnings: list[MappingWarning]


_REQUIRED_002 = ("message_id", "user_input", "agent_output")


def _lookup(raw: Any, path: str) -> Any:
    cur = raw
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                idx = int(part)
            except ValueError:
                return None
            if 0 <= idx < len(cur):
                cur = cur[idx]
            else:
                return None
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _resolve_output_type(raw: dict, spec) -> Optional[str]:
    if spec is None:
        return "text"
    if isinstance(spec, str):
        val = _lookup(raw, spec)
        return val if isinstance(val, str) else None
    if isinstance(spec, OutputTypeLiteral):
        return spec.literal
    if isinstance(spec, OutputTypeInfer):
        val = _lookup(raw, spec.infer_from)
        if not isinstance(val, str):
            return None
        return spec.mapping.get(val)
    return None


def _normalize_attachments(val: Any) -> list[dict]:
    if not isinstance(val, list):
        return []
    out: list[dict] = []
    for a in val:
        if isinstance(a, str):
            out.append({"kind": "file", "url": a})
        elif isinstance(a, dict) and a.get("url"):
            a.setdefault("kind", "file")
            out.append(a)
    return out


def map_messages(raw_messages: list[dict], schema_map: SchemaMap) -> MappingResult:
    messages: list[dict] = []
    warnings: list[MappingWarning] = []
    skipped = 0

    for raw in raw_messages:
        if not isinstance(raw, dict):
            skipped += 1
            continue
        normalized: dict[str, Any] = {
            "message_id": _lookup(raw, schema_map.message_id),
            "user_input": _lookup(raw, schema_map.user_input) or "",
            "agent_output": _lookup(raw, schema_map.agent_output),
        }
        if schema_map.session_id:
            normalized["session_id"] = _lookup(raw, schema_map.session_id)
        if schema_map.user_id:
            normalized["user_id"] = _lookup(raw, schema_map.user_id)
        if schema_map.agent_name:
            normalized["agent_name"] = _lookup(raw, schema_map.agent_name)
        if schema_map.timestamp:
            normalized["timestamp"] = _lookup(raw, schema_map.timestamp)
        normalized["output_type"] = _resolve_output_type(raw, schema_map.output_type) or "text"
        if schema_map.attachments:
            normalized["attachments"] = _normalize_attachments(
                _lookup(raw, schema_map.attachments)
            )
        else:
            normalized["attachments"] = []

        missing = [f for f in _REQUIRED_002 if normalized.get(f) in (None, "")]
        if missing:
            skipped += 1
            warnings.append(
                MappingWarning(
                    code="schema_skip",
                    message=f"Skipped row: missing required normalized fields: {', '.join(missing)}",
                )
            )
            continue

        if schema_map.metadata_passthrough:
            mapped_paths = {
                schema_map.message_id,
                schema_map.session_id,
                schema_map.user_id,
                schema_map.agent_name,
                schema_map.timestamp,
                schema_map.user_input,
                schema_map.agent_output,
            }
            if schema_map.attachments:
                mapped_paths.add(schema_map.attachments)
            top_level_mapped = {
                p.split(".", 1)[0] for p in mapped_paths if isinstance(p, str)
            }
            normalized["metadata"] = {
                k: v for k, v in raw.items() if k not in top_level_mapped
            }
        else:
            normalized["metadata"] = {}

        messages.append(normalized)

    if skipped and not any(w.code == "schema_skip_summary" for w in warnings):
        warnings.append(
            MappingWarning(
                code="schema_skip_summary",
                message=f"{skipped} row(s) dropped by schema mapper",
            )
        )
    return MappingResult(messages=messages, warnings=warnings)
