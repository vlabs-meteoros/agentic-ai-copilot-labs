"""Test fixtures. No model, no MongoDB, no Mem0: a scripted fake model, an in-memory checkpointer and a fake memory."""
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver

from kavericode.agent import build_graph
from kavericode.tools import make_tools


class ScriptedModel(BaseChatModel):
    """Returns the scripted replies in order, and records every list of messages it was sent."""

    replies: list = []
    received: list = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.received.append(list(messages))
        reply = self.replies.pop(0) if self.replies else AIMessage("(no more scripted replies)")
        return ChatResult(generations=[ChatGeneration(message=reply)])


def call(name: str, call_id: str, **args) -> AIMessage:
    """An AIMessage that asks for one tool call."""
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


class FakeMemory:
    """Stands in for LongTermMemory."""

    def __init__(self, facts=None):
        self.facts = list(facts or [])
        self.learned = []
        self.episodes = []

    def recall(self, query, limit=5):
        return [{"id": f"m{i}", "memory": f, "metadata": {"type": "semantic"}} for i, f in enumerate(self.facts)]

    def recent_episodes(self, limit=2):
        return [{"id": f"e{i}", "memory": e, "metadata": {"type": "episodic"}} for i, e in enumerate(self.episodes)][-limit:]

    def learn(self, user_text, assistant_text):
        self.learned.append((user_text, assistant_text))
        return [{"id": "new", "memory": f"learned from: {user_text}", "event": "ADD"}]


@pytest.fixture
def workspace(tmp_path):
    """A tiny project for the assistant to work on."""
    (tmp_path / "calc.py").write_text('def add(a, b):\n    """Add."""\n    return a - b\n', encoding="utf-8")
    (tmp_path / "KAVERICODE.md").write_text("- Use type hints.\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def model():
    return ScriptedModel(replies=[], received=[])


@pytest.fixture
def memory():
    return FakeMemory(facts=["Prefers pytest.mark.parametrize for table tests"])


@pytest.fixture
def checkpointer():
    return InMemorySaver()


@pytest.fixture
def graph(model, workspace, memory, checkpointer):
    return build_graph(model, make_tools(workspace), workspace, memory, checkpointer)


def thread(name="t1") -> dict:
    return {"configurable": {"thread_id": name}}
