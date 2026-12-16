import json
from openai import OpenAI
from .base import BaseLLMClient, LLMError, extract_json

class OpenAICompatClient(BaseLLMClient):
    def __init__(self, api_key: str, base_url: str, model: str, provider: str):
        super().__init__(model)
        self.provider_name = provider
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def structured(self, system: str, prompt: str, model):
        def invoke():
            schema = json.dumps(model.model_json_schema(), indent=2)
            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0.2,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system + "\nReturn only valid JSON matching this schema:\n" + schema},
                    {"role": "user", "content": prompt},
                ],
            )
            raw = response.choices[0].message.content or ""
            if not raw:
                raise LLMError("Provider returned an empty response")
            return model.model_validate_json(extract_json(raw))
        return self.with_backoff(invoke)
