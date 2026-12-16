from google import genai
from google.genai import types
from .base import BaseLLMClient, LLMError, extract_json

class GeminiClient(BaseLLMClient):
    provider_name = "gemini"
    def __init__(self, api_key: str, model: str):
        super().__init__(model)
        self.client = genai.Client(api_key=api_key)

    def structured(self, system: str, prompt: str, model):
        def invoke():
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=model,
                ),
            )
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, model):
                return parsed
            raw = response.text or ""
            if not raw:
                raise LLMError("Gemini returned an empty response")
            return model.model_validate_json(extract_json(raw))
        return self.with_backoff(invoke)
