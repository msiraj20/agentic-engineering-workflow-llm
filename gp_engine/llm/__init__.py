from .base import BaseLLMClient, LLMError
from .gemini import GeminiClient
from .openai_compat import OpenAICompatClient
from .mock import MockClient
from ..config import GPConfig

def create_llm(config: GPConfig) -> BaseLLMClient:
    if config.provider == "mock":
        return MockClient()
    if config.provider == "gemini":
        if not config.api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        return GeminiClient(config.api_key, config.model)
    if config.provider in {"groq", "openai_compat", "ollama"}:
        if not config.api_key:
            raise LLMError("Provider API key is not set")
        return OpenAICompatClient(config.api_key, config.base_url or "http://localhost:11434/v1", config.model, config.provider)
    raise LLMError(f"Unsupported provider: {config.provider}")
