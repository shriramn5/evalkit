from .base import LLMAdapter, LLMAnalyzeResponse, LLMError, LLMTimeout
from .azure_anthropic import AzureAnthropicAdapter
from .openai_adapter import OpenAIAdapter
from .ollama_adapter import OllamaAdapter


def build_adapter(llm_cfg) -> LLMAdapter:
    if llm_cfg.provider == "azure_anthropic":
        return AzureAnthropicAdapter(llm_cfg.azure_anthropic, llm_cfg.system_prompt)
    if llm_cfg.provider == "openai":
        return OpenAIAdapter(llm_cfg.openai, llm_cfg.system_prompt)
    if llm_cfg.provider == "ollama":
        return OllamaAdapter(llm_cfg.ollama, llm_cfg.system_prompt)
    raise ValueError(f"Unknown llm.provider: {llm_cfg.provider}")


__all__ = [
    "LLMAdapter",
    "LLMAnalyzeResponse",
    "LLMError",
    "LLMTimeout",
    "AzureAnthropicAdapter",
    "OpenAIAdapter",
    "OllamaAdapter",
    "build_adapter",
]
