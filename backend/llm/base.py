from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class LLMAnalyzeResponse:
    session_summary: str
    suggestions: list[dict]  # [{message_id: str, suggested_ideal_response: str}]


class LLMError(RuntimeError):
    def __init__(self, message: str, *, provider: str) -> None:
        super().__init__(message)
        self.provider = provider


class LLMTimeout(LLMError):
    def __init__(self, *, provider: str, timeout_seconds: int) -> None:
        super().__init__(f"LLM timed out after {timeout_seconds}s", provider=provider)
        self.timeout_seconds = timeout_seconds


class LLMAdapter(ABC):
    provider: str

    @abstractmethod
    async def analyze(
        self, *, session_context: list[dict], selected_message_ids: list[str]
    ) -> LLMAnalyzeResponse: ...
