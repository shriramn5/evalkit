import httpx

from ._shared import build_user_prompt, parse_response_text
from .base import LLMAdapter, LLMAnalyzeResponse, LLMError, LLMTimeout


class AzureAnthropicAdapter(LLMAdapter):
    provider = "azure_anthropic"

    def __init__(self, cfg, system_prompt: str) -> None:
        self._cfg = cfg
        self._system_prompt = system_prompt

    async def analyze(
        self, *, session_context: list[dict], selected_message_ids: list[str]
    ) -> LLMAnalyzeResponse:
        payload = {
            "model": self._cfg.model,
            "max_tokens": 2048,
            "system": self._system_prompt,
            "messages": [
                {
                    "role": "user",
                    "content": build_user_prompt(session_context, selected_message_ids),
                }
            ],
        }
        headers = {
            "x-api-key": self._cfg.api_key,
            "anthropic-version": self._cfg.anthropic_version,
            "content-type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
                resp = await client.post(self._cfg.endpoint, headers=headers, json=payload)
        except httpx.TimeoutException:
            raise LLMTimeout(provider=self.provider, timeout_seconds=self._cfg.timeout_seconds)
        except httpx.HTTPError as e:
            raise LLMError(f"Azure Anthropic transport error: {e}", provider=self.provider) from e

        if resp.status_code >= 400:
            raise LLMError(
                f"Azure Anthropic returned HTTP {resp.status_code}", provider=self.provider
            )
        body = resp.json()
        text = body.get("content", [{}])[0].get("text", "") if isinstance(body.get("content"), list) else ""
        return parse_response_text(text)
