from __future__ import annotations
import json, re, time, random
from abc import ABC, abstractmethod
from typing import TypeVar
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

class LLMError(RuntimeError):
    pass

def extract_json(text: str) -> str:
    text = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if match:
        return match.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        return text[start:end+1]
    return text

class BaseLLMClient(ABC):
    provider_name = "base"
    def __init__(self, model: str):
        self.model = model
        self.call_count = 0

    def with_backoff(self, fn):
        last = None
        for attempt in range(5):
            self.call_count += 1
            try:
                return fn()
            except Exception as exc:
                last = exc
                msg = str(exc).lower()
                retryable = any(x in msg for x in ("429", "quota", "rate limit", "503", "502", "timeout", "temporarily"))
                if not retryable or attempt == 4:
                    break
                time.sleep(min(30, (2 ** attempt) + random.uniform(.2, 1)))
        raise LLMError(f"{self.provider_name}/{self.model} failed: {last}")

    @abstractmethod
    def structured(self, system: str, prompt: str, model: type[T]) -> T:
        pass
