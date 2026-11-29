"""Settings for KaveriAsk: environment variables, or the labs repository's .env file.

| Setting            | Default                        | What it is                                         |
|--------------------|--------------------------------|----------------------------------------------------|
| REDIS_URL          | redis://localhost:6379/0       | The Redis-compatible server (Garnet on the lab VM) |
| LLM_PROVIDER       | azure                          | azure, ollama or fake                              |
| FAKE_LLM_SECONDS   | 1.5                            | How long the fake model "thinks" per answer        |
| OLLAMA_BASE_URL    | http://localhost:11434/v1      | Ollama's OpenAI-compatible API                     |
| OLLAMA_MODEL       | qwen2.5:1.5b                   | The Ollama model to use                            |
"""
import os
from dataclasses import dataclass
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
KB_PATH = APP_ROOT / "data" / "helpdesk_kb.json"
PROVIDERS = ("azure", "ollama", "fake")


def load_env() -> None:
    """Load the first .env found (current folder and its parents, LABS_ENV, then the labs repository on the Desktop)."""
    from dotenv import load_dotenv

    candidates = [folder / ".env" for folder in [Path.cwd(), *Path.cwd().parents][:4]]
    if os.getenv("LABS_ENV"):
        candidates.append(Path(os.environ["LABS_ENV"]))
    candidates.append(Path.home() / "Desktop" / "agentic-ai-copilot-labs" / ".env")
    for path in candidates:
        if path.is_file():
            load_dotenv(path, override=False)  # variables already set in the terminal win
            return


def setting(*names: str, default: str = "") -> str:
    """The first of these environment variables that is set and isn't a <placeholder>."""
    for name in names:
        value = os.getenv(name, "").strip()
        if value and not value.startswith("<"):
            return value
    return default


@dataclass(frozen=True)
class Settings:
    redis_url: str = "redis://localhost:6379/0"
    llm_provider: str = "azure"
    fake_llm_seconds: float = 1.5
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen2.5:1.5b"


def get_settings() -> Settings:
    """Read the settings (loading .env first)."""
    load_env()
    return Settings(
        redis_url=setting("REDIS_URL", default=Settings.redis_url),
        llm_provider=setting("LLM_PROVIDER", default=Settings.llm_provider).lower(),
        fake_llm_seconds=float(setting("FAKE_LLM_SECONDS", default=str(Settings.fake_llm_seconds))),
        ollama_base_url=setting("OLLAMA_BASE_URL", default=Settings.ollama_base_url),
        ollama_model=setting("OLLAMA_MODEL", default=Settings.ollama_model),
    )
