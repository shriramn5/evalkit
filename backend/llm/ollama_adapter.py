import httpx

from ._shared import build_user_prompt, parse_response_text
from .base import LLMAdapter, LLMAnalyzeResponse, LLMError, LLMTimeout


class OllamaAdapter(LLMAdapter):
    provider = "ollama"

    def __init__(self, cfg, system_prompt: str) -> None:
        self._cfg = cfg
        self._system_prompt = system_prompt

    async def analyze(
        self, *, session_context: list[dict], selected_message_ids: list[str]
    ) -> LLMAnalyzeResponse:
        payload = {
            "model": self._cfg.model,
            "system": self._system_prompt,
            "prompt": build_user_prompt(session_context, selected_message_ids),
            "stream": False,
            "format": "json",
        }
        try:
            async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
                resp = await client.post(f"{self._cfg.endpoint}/api/generate", json=payload)
        except httpx.TimeoutException:
            raise LLMTimeout(provider=self.provider, timeout_seconds=self._cfg.timeout_seconds)
        except httpx.HTTPError as e:
            raise LLMError(f"Ollama transport error: {e}", provider=self.provider) from e

        if resp.status_code >= 400:
            raise LLMError(f"Ollama returned HTTP {resp.status_code}", provider=self.provider)
        body = resp.json()
        text = body.get("response", "")
        return parse_response_text(text)
