"""Settings for KaveriCode: environment variables, or the labs repository's .env file.

| Setting               | Default                                   | What it is                                               |
|-----------------------|-------------------------------------------|----------------------------------------------------------|
| MONGODB_URI           | (none: from your trainer)                 | The shared MongoDB Atlas cluster: checkpoints go there   |
| PARTICIPANT_ID        | the computer's name                       | Your name for the lab: your database is kavericode_<id>  |
| MONGODB_DB            | kavericode_<participant id>               | Override the database name                               |
| KAVERICODE_WORKSPACE  | the current folder                        | The project the assistant works on                       |
| KAVERICODE_HOME       | %USERPROFILE%\\.kavericode                 | Where long-term memory (Mem0) is kept on this computer   |
| AZURE_AI_ENDPOINT, AZURE_AI_KEY, AZURE_OPENAI_DEPLOYMENT  | (labs .env)   | The shared Azure OpenAI deployment                       |
"""
import os
import re
import socket
from dataclasses import dataclass
from pathlib import Path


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


def participant_id() -> str:
    """PARTICIPANT_ID, or the computer's name: lower case letters, digits and underscores only."""
    raw = setting("PARTICIPANT_ID") or os.getenv("COMPUTERNAME") or socket.gethostname()
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")[:30] or "participant"


@dataclass(frozen=True)
class Settings:
    participant: str
    mongodb_uri: str
    mongodb_db: str
    workspace: Path
    home: Path


def get_settings(workspace: str | None = None) -> Settings:
    """Read the settings (loading .env first)."""
    load_env()
    who = participant_id()
    return Settings(
        participant=who,
        mongodb_uri=setting("MONGODB_URI"),
        mongodb_db=setting("MONGODB_DB", default=f"kavericode_{who}"),
        workspace=Path(workspace or setting("KAVERICODE_WORKSPACE") or Path.cwd()).resolve(),
        home=Path(setting("KAVERICODE_HOME") or Path.home() / ".kavericode"),
    )


def azure_settings() -> tuple[str, str, str]:
    """(base_url, key, deployment) for the Azure OpenAI v1 API. Raises SystemExit with a clear message if .env isn't set up."""
    endpoint = setting("AZURE_OPENAI_ENDPOINT", "AZURE_AI_ENDPOINT")
    key = setting("AZURE_OPENAI_API_KEY", "AZURE_AI_KEY")
    if not endpoint or not key:
        raise SystemExit("AZURE_AI_ENDPOINT / AZURE_AI_KEY are missing: check the labs' .env file (same values as Day 7).")
    return endpoint.rstrip("/") + "/openai/v1/", key, setting("AZURE_OPENAI_DEPLOYMENT", default="gpt-4.1-mini")
