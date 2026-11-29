"""The language models KaveriAsk can use. All three have the same small interface: .name and .chat(messages) -> str.

* azure:  the shared Azure OpenAI deployment (AZURE_AI_ENDPOINT, AZURE_AI_KEY, AZURE_OPENAI_DEPLOYMENT in .env)
* ollama: a local model served by Ollama (OLLAMA_BASE_URL, OLLAMA_MODEL). Ollama speaks the same API as OpenAI.
* fake:   no model at all. Waits FAKE_LLM_SECONDS, then quotes the first article. Free and predictable: for load tests.
"""
import re
import time

from .config import PROVIDERS, Settings, setting


class OpenAICompatibleLLM:
    """A chat model behind an OpenAI-compatible API (Azure OpenAI v1 API, or Ollama)."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str):
        from openai import OpenAI

        self.name = f"{name}:{model}"
        self.model = model
        self.client = OpenAI(base_url=base_url, api_key=api_key, max_retries=3, timeout=120)

    def chat(self, messages: list[dict]) -> str:
        """Send the messages, return the model's reply."""
        response = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0.2, max_tokens=300)
        return (response.choices[0].message.content or "").strip()


class FakeLLM:
    """Pretends to be a model: sleeps, then answers with the first sentence of the first article in the prompt."""

    def __init__(self, seconds: float = 1.5):
        self.name = "fake"
        self.seconds = seconds

    def chat(self, messages: list[dict]) -> str:
        """A canned answer built from the prompt, after a delay that stands in for the model's thinking time."""
        time.sleep(self.seconds)
        match = re.search(r"\[(KB-\d+)\] [^\n]*\n(.+?[.!?])(?:\s|$)", messages[-1]["content"])
        if not match:
            return "(fake model) I don't know. Please raise a helpdesk ticket."
        return f"(fake model) {match.group(2).strip()} [{match.group(1)}]"


def make_llm(provider: str, settings: Settings):
    """Create the model for a provider name: azure, ollama or fake."""
    if provider == "fake":
        return FakeLLM(settings.fake_llm_seconds)
    if provider == "ollama":
        return OpenAICompatibleLLM("ollama", settings.ollama_base_url, "ollama", settings.ollama_model)
    if provider == "azure":
        endpoint = setting("AZURE_OPENAI_ENDPOINT", "AZURE_AI_ENDPOINT")
        key = setting("AZURE_OPENAI_API_KEY", "AZURE_AI_KEY")
        if not endpoint or not key:
            raise SystemExit("AZURE_AI_ENDPOINT / AZURE_AI_KEY are missing: check the labs' .env file (same values as Day 7).")
        deployment = setting("AZURE_OPENAI_DEPLOYMENT", default="gpt-4.1-mini")
        return OpenAICompatibleLLM("azure", endpoint.rstrip("/") + "/openai/v1/", key, deployment)
    raise SystemExit(f"Unknown LLM provider {provider!r}: use one of {', '.join(PROVIDERS)}")
