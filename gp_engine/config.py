from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

@dataclass
class GPConfig:
    provider: str = "mock"
    model: str = "mock-deterministic-v1"
    api_key: str | None = None
    base_url: str | None = None
    output_dir: str = str(Path.cwd() / "runs")
    repo_path: str | None = None
    approve_gates: bool = False
    max_workers: int = 3
    max_heal_attempts: int = 2
    test_timeout_seconds: int = 60

    @classmethod
    def from_env(cls, *, provider: str | None = None, model: str | None = None,
                 output_dir: str | None = None, repo_path: str | None = None,
                 approve_gates: bool = False) -> "GPConfig":
        chosen = (provider or os.getenv("GP_PROVIDER") or "mock").lower()
        key = None
        base = os.getenv("GP_BASE_URL")
        if chosen == "gemini":
            key = os.getenv("GEMINI_API_KEY")
            chosen_model = model or os.getenv("GP_MODEL") or "gemini-3.5-flash-lite"
        elif chosen in {"groq", "openai_compat"}:
            key = os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")
            chosen_model = model or os.getenv("GP_MODEL") or ("openai/gpt-oss-120b" if chosen == "groq" else "qwen2.5-coder:7b")
            if chosen == "groq": base = base or "https://api.groq.com/openai/v1"
        elif chosen == "ollama":
            key = "ollama"
            base = base or "http://localhost:11434/v1"
            chosen_model = model or os.getenv("GP_MODEL") or "qwen2.5-coder:7b"
        else:
            chosen = "mock"
            chosen_model = "mock-deterministic-v1"
        return cls(provider=chosen, model=chosen_model, api_key=key, base_url=base,
                   output_dir=output_dir or str(Path.cwd() / "runs"), repo_path=repo_path,
                   approve_gates=approve_gates,
                   max_heal_attempts=int(os.getenv("GP_MAX_HEAL_ATTEMPTS", "2")))
