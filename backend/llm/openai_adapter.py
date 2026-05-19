import httpx

from ._shared import build_user_prompt, parse_response_text
from .base import LLMAdapter, LLMAnalyzeResponse, LLMError, LLMTimeout


class OpenAIAdapter(LLMAdapter):
    provider = "openai"

    def __init__(self, cfg, system_prompt: str) -> None:
        self._cfg = cfg
        self._system_prompt = system_prompt

    async def analyze(
        self, *, session_context: list[dict], selected_message_ids: list[str]
    ) -> LLMAnalyzeResponse:
        payload = {
            "model": self._cfg.model,
            "messages": [
                {"role": "system", "content": self._system_prompt},
                {"role": "user", "content": build_user_prompt(session_context, selected_message_ids)},
            ],
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self._cfg.api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException:
            raise LLMTimeout(provider=self.provider, timeout_seconds=self._cfg.timeout_seconds)
        except httpx.HTTPError as e:
            raise LLMError(f"OpenAI transport error: {e}", provider=self.provider) from e

        if resp.status_code >= 400:
            raise LLMError(f"OpenAI returned HTTP {resp.status_code}", provider=self.provider)
        body = resp.json()
        choices = body.get("choices") or []
        text = choices[0].get("message", {}).get("content", "") if choices else ""
        return parse_response_text(text)
