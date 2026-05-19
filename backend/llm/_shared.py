import json
from typing import Any

from .base import LLMAnalyzeResponse


def build_user_prompt(session_context: list[dict], selected_message_ids: list[str]) -> str:
    trimmed = []
    for m in session_context:
        trimmed.append(
            {
                "id": m.get("id"),
                "selected": m.get("id") in selected_message_ids,
                "user_input": m.get("user_input"),
                "agent_output": m.get("agent_output"),
                "output_type": m.get("output_type"),
            }
        )
    return (
        "Here is a session transcript as JSON. Only the messages with selected=true "
        "need suggested ideal responses; the rest are context.\n"
        f"{json.dumps(trimmed, ensure_ascii=False)}\n\n"
        'Respond with JSON of the shape: {"session_summary": string, '
        '"suggestions": [{"message_id": string, "suggested_ideal_response": string}]}.'
    )


def parse_response_text(text: str) -> LLMAnalyzeResponse:
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise
        obj = json.loads(text[start : end + 1])
    return LLMAnalyzeResponse(
        session_summary=obj.get("session_summary", ""),
        suggestions=obj.get("suggestions", []),
    )
