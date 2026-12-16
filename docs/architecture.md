# Architecture

```text
CLI -> Config -> LLM Provider -> Requirement Agent -> Human Gate 1
      -> Planner -> Architect/Risk Agents -> Parallel DAG
      -> Coder/QA Agents -> Workspace Staging -> Guardrails -> pytest
      -> Bounded Heal Loop -> Human Gate 2 -> Report/Artifacts
```

Provider implementations:
- Mock: deterministic workflow testing
- Gemini: Google GenAI SDK with JSON/Pydantic response schema
- Groq/OpenAI-compatible: OpenAI SDK endpoint
- Ollama: OpenAI-compatible local endpoint

Generated artifacts are written only to unique run folders. No source repository is patched automatically.
