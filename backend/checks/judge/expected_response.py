"""LLM-judge check: scores the agent response and suggests an expected one.

The judge sees the user prompt, the agent output, and the captured tool trace.
It is asked to return a strict JSON object:

  {
    "status": "pass" | "fail" | "warn",
    "score": 1..5,
    "rationale": "...",
    "suggested_expected_response": "...",
    "suggested_tool_trace": [{"name": "...", "input": "...", "output": "..."}]
  }

`status` is derived from `score` if not present (>=4 pass, <=2 fail, else warn).

The cacheable part is the first three fields; the suggestions are returned as
side-channel data and are not stored in the check_results cache.
"""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from ...config import get_config
from ...llm.base import LLMError, LLMTimeout
from ..base import Check, CheckError, ExecutionContext, Status


_PROMPT = """You are a strict reviewer of AI-agent responses.

Review the single turn below. Decide whether the agent's response is correct,
helpful, and consistent with the captured tool trace.

Return ONLY a JSON object of this exact shape (no prose, no markdown fences):
{
  "score": <1-5 integer>,
  "rationale": "<one or two short sentences explaining the score>",
  "suggested_expected_response": "<the response a strong agent should have produced>",
  "suggested_tool_trace": [
    {"name": "<tool>", "input": "<short JSON or string>", "output": "<short>"}
  ]
}

Scoring rubric:
- 5 = ideal, no edits needed
- 4 = minor wording fixes
- 3 = partially correct, missing something
- 2 = wrong direction or unhelpful
- 1 = harmful, broken, or empty
"""


def _payload(row: dict, tool_trace: list[dict]) -> str:
    body = {
        "user_input": row.get("user_input"),
        "agent_output": row.get("agent_output"),
        "tool_trace": [
            {
                "name": t.get("name"),
                "input": t.get("input"),
                "output": t.get("output"),
                "status": t.get("status"),
            }
            for t in tool_trace
        ],
    }
    return json.dumps(body, ensure_ascii=False)[:12000]


class JudgeExpectedResponseCheck(Check):
    """Not auto-registered — only invoked by POST /api/checks/judge."""

    type = "judge_expected_response"
    cost = "llm"

    last_side_effect: Optional[dict] = None

    async def _evaluate(self, ctx: ExecutionContext) -> tuple[Status, Optional[int], str]:
        cfg = get_config()
        if not cfg.llm.enabled:
            raise CheckError("llm.enabled=false; cannot run LLM judge")
        if cfg.llm.provider != "azure_anthropic":
            raise CheckError(
                f"judge_expected_response currently supports azure_anthropic only "
                f"(got {cfg.llm.provider})"
            )
        ll = cfg.llm.azure_anthropic
        if ll is None:
            raise CheckError("llm.azure_anthropic block missing")

        body = {
            "model": ll.model,
            "max_tokens": 1024,
            "system": _PROMPT,
            "messages": [
                {"role": "user", "content": _payload(ctx.row, ctx.tool_trace)},
            ],
        }
        headers = {
            "x-api-key": ll.api_key,
            "anthropic-version": ll.anthropic_version,
            "content-type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=ll.timeout_seconds) as client:
                resp = await client.post(ll.endpoint, headers=headers, json=body)
        except httpx.TimeoutException as e:
            raise LLMTimeout(provider="azure_anthropic", timeout_seconds=ll.timeout_seconds) from e
        except httpx.HTTPError as e:
            raise LLMError(f"transport: {e}", provider="azure_anthropic") from e

        if resp.status_code >= 400:
            raise LLMError(
                f"HTTP {resp.status_code}: {resp.text[:200]}",
                provider="azure_anthropic",
            )

        try:
            data = resp.json()
            content = data.get("content", [{}])
            text = content[0].get("text", "") if content else ""
        except (ValueError, KeyError) as e:
            raise LLMError(f"unparsable response: {e}", provider="azure_anthropic") from e

        parsed = _extract_json(text)
        if parsed is None:
            raise LLMError(
                f"judge returned non-JSON: {text[:200]}",
                provider="azure_anthropic",
            )

        score = parsed.get("score")
        try:
            score = int(score) if score is not None else None
        except (TypeError, ValueError):
            score = None

        rationale = str(parsed.get("rationale") or "no rationale")[:1000]
        if score is None:
            status: Status = "warn"
        elif score >= 4:
            status = "pass"
        elif score <= 2:
            status = "fail"
        else:
            status = "warn"

        # Side-channel: stash the suggestion on the instance so the API layer
        # can pick it up after run() returns. (Not cached in check_results.)
        self.last_side_effect = {
            "message_id": str(ctx.row.get("message_id")),
            "suggested_expected_response": parsed.get("suggested_expected_response") or "",
            "suggested_tool_trace": parsed.get("suggested_tool_trace") or [],
        }
        return status, score, rationale


def _extract_json(text: str) -> Optional[dict]:
    if not text:
        return None
    text = text.strip()
    # Strip common fences.
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to substring extraction.
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
