"""Long-term memory with Mem0: what the assistant keeps between conversations.

| Memory type | What it holds                                  | Where it lives in KaveriCode                         |
|-------------|------------------------------------------------|------------------------------------------------------|
| Short-term  | this conversation's messages                   | the graph state, saved by the checkpointer (MongoDB) |
| Semantic    | facts and preferences ("I use pytest.mark...")  | Mem0, type "semantic": extracted by the model        |
| Episodic    | what happened in earlier sessions              | Mem0, type "episodic": a summary written at /end     |
| Procedural  | how to work in this project                    | KAVERICODE.md in the project, read at every start    |

Mem0 keeps its vectors in a local Qdrant folder and its history in SQLite, under KAVERICODE_HOME (one folder per participant id).
It uses the shared Azure OpenAI deployment to extract facts, and the small local embedding model to search them.
"""
import logging
import os
from datetime import datetime
from pathlib import Path

os.environ.setdefault("MEM0_TELEMETRY", "False")  # Mem0 sends anonymous usage data unless this is off
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # no progress bar when the embedding model loads
logging.getLogger("huggingface_hub.utils._http").setLevel(logging.ERROR)  # no "unauthenticated requests" note
logging.getLogger("mem0").setLevel(logging.ERROR)  # no notes about optional extras (spaCy, fastembed) we don't use

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EXTRACTION_PROMPT = (
    "Extract facts worth remembering about the USER for future coding sessions: their preferences for code, tests and style, "
    "their name and role, the projects and tools they use, and decisions they make. Ignore greetings, questions and anything "
    "that is only about this one task. Never store passwords, keys or other secrets."
)


class LongTermMemory:
    """Semantic and episodic memory for one user, backed by Mem0."""

    def __init__(self, user_id: str, folder: Path, llm_base_url: str, llm_key: str, llm_model: str):
        from mem0 import Memory

        folder.mkdir(parents=True, exist_ok=True)
        self.user_id = user_id
        self.mem0 = Memory.from_config({
            "llm": {"provider": "openai", "config": {
                "model": llm_model, "openai_base_url": llm_base_url, "api_key": llm_key, "temperature": 0}},
            "embedder": {"provider": "huggingface", "config": {"model": EMBEDDING_MODEL, "embedding_dims": 384}},
            "vector_store": {"provider": "qdrant", "config": {
                "collection_name": "kavericode", "path": str(folder / "qdrant"), "embedding_model_dims": 384, "on_disk": True}},
            "history_db_path": str(folder / "history.db"),
            "custom_instructions": EXTRACTION_PROMPT,
        })

    def recall(self, query: str, limit: int = 20) -> list[dict]:
        """The facts (semantic memories) for this request: all of them while there are few, else the most related ones."""
        facts = self.all("semantic")
        if len(facts) <= limit:
            return facts
        return self.mem0.search(query, top_k=limit, filters={"user_id": self.user_id, "type": "semantic"})["results"]

    def recent_episodes(self, limit: int = 2) -> list[dict]:
        """The newest episodic memories (session summaries)."""
        episodes = self.all("episodic")
        return sorted(episodes, key=lambda m: m.get("created_at") or "", reverse=True)[:limit]

    def learn(self, user_text: str, assistant_text: str) -> list[dict]:
        """Let Mem0's model pick out facts worth keeping from one exchange (semantic memory). Returns what it stored."""
        messages = [{"role": "user", "content": user_text}, {"role": "assistant", "content": assistant_text[:2000]}]
        return self.mem0.add(messages, user_id=self.user_id, metadata={"type": "semantic"}).get("results", [])

    def remember(self, fact: str) -> None:
        """Store a fact exactly as given (semantic memory, no model call)."""
        self.mem0.add([{"role": "user", "content": fact}], user_id=self.user_id, metadata={"type": "semantic"}, infer=False)

    def add_episode(self, summary: str) -> None:
        """Store a session summary (episodic memory), dated."""
        dated = f"[{datetime.now():%Y-%m-%d %H:%M}] {summary}"
        self.mem0.add([{"role": "user", "content": dated}], user_id=self.user_id, metadata={"type": "episodic"}, infer=False)

    def all(self, kind: str | None = None) -> list[dict]:
        """Every memory of this user, or only one type ("semantic" or "episodic")."""
        filters = {"user_id": self.user_id}
        if kind:
            filters["type"] = kind
        return self.mem0.get_all(filters=filters, top_k=200)["results"]

    def forget(self, memory_id: str) -> None:
        """Delete one memory."""
        self.mem0.delete(memory_id)


def memory_type(m: dict) -> str:
    """'semantic' or 'episodic' (from the metadata Mem0 keeps with each memory)."""
    return (m.get("metadata") or {}).get("type", "semantic")
