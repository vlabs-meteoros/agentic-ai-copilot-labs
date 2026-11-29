from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command

from kavericode import sessions

from .conftest import call, thread


def ask(graph, text, name="t1"):
    return graph.invoke({"messages": [HumanMessage(text)]}, thread(name))


def test_the_agent_reads_a_file_then_answers(graph, model):
    model.replies = [call("read_file", "c1", path="calc.py"), AIMessage("add() subtracts: that's the bug.")]
    result = ask(graph, "Why is add wrong?")
    kinds = [type(m).__name__ for m in result["messages"]]
    assert kinds == ["HumanMessage", "AIMessage", "ToolMessage", "AIMessage"]
    assert "return a - b" in result["messages"][2].content
    assert result["messages"][-1].content == "add() subtracts: that's the bug."


def test_the_system_prompt_has_rules_and_memories(graph, model, memory):
    memory.episodes = ["[2026-12-01 10:00] (thread main) Fixed working_days."]
    model.replies = [AIMessage("ok")]
    ask(graph, "hello")
    system = model.received[0][0]
    assert isinstance(system, SystemMessage)
    assert "- Use type hints." in system.content                          # procedural (KAVERICODE.md)
    assert "- Prefers pytest.mark.parametrize" in system.content          # semantic
    assert "- [2026-12-01 10:00] (thread main) Fixed working_days." in system.content  # episodic


def test_learn_runs_once_per_exchange(graph, model, memory):
    model.replies = [call("list_files", "c1"), AIMessage("Two files."), AIMessage("Bye.")]
    first = ask(graph, "What files are there?")
    ask(graph, "Thanks")
    assert memory.learned == [("What files are there?", "Two files."), ("Thanks", "Bye.")]
    assert first["learned"] == ["learned from: What files are there?"]


def test_a_thread_remembers_earlier_messages_and_others_dont(graph, model):
    model.replies = [AIMessage("Hi Asha."), AIMessage("Your name is Asha."), AIMessage("I don't know your name.")]
    ask(graph, "My name is Asha.")
    ask(graph, "What's my name?")
    assert [m.content for m in model.received[1] if isinstance(m, HumanMessage)] == ["My name is Asha.", "What's my name?"]
    ask(graph, "What's my name?", name="t2")
    assert [m.content for m in model.received[2] if isinstance(m, HumanMessage)] == ["What's my name?"]


def test_write_file_waits_for_approval_and_no_changes_nothing(graph, model, workspace):
    fixed = 'def add(a, b):\n    """Add."""\n    return a + b\n'
    model.replies = [call("write_file", "c1", path="calc.py", content=fixed), AIMessage("Left it unchanged.")]
    ask(graph, "Fix add")
    state = graph.get_state(thread())
    assert state.next == ("tools",) and len(state.interrupts) == 1
    request = state.interrupts[0].value
    assert request["path"] == "calc.py" and "-    return a - b" in request["diff"] and "+    return a + b" in request["diff"]
    assert "a - b" in (workspace / "calc.py").read_text()  # not written yet
    result = graph.invoke(Command(resume=False), thread())
    assert "a - b" in (workspace / "calc.py").read_text()
    assert "did NOT approve" in [m for m in result["messages"] if isinstance(m, ToolMessage)][0].content


def test_write_file_yes_writes_the_file(graph, model, workspace):
    fixed = 'def add(a, b):\n    """Add."""\n    return a + b\n'
    model.replies = [call("write_file", "c1", path="calc.py", content=fixed), AIMessage("Fixed.")]
    ask(graph, "Fix add")
    graph.invoke(Command(resume=True), thread())
    assert (workspace / "calc.py").read_text(encoding="utf-8") == fixed


def test_turns_and_rewind(graph, model):
    model.replies = [AIMessage("one"), AIMessage("two"), AIMessage("three"), AIMessage("two again")]
    for text in ["first", "second", "third"]:
        ask(graph, text)
    done = sessions.turns(graph, thread())
    assert [(t.number, t.question, t.answer) for t in done] == [(1, "first", "one"), (2, "second", "two"), (3, "third", "three")]
    assert sessions.checkpoint_count(graph, thread()) > 3 * 3  # a checkpoint after every step
    # rewind to just after exchange 1, then continue from there
    graph.invoke({"messages": [HumanMessage("second, take two")]}, done[0].config)
    sent = [m.content for m in model.received[-1] if isinstance(m, HumanMessage)]
    assert sent == ["first", "second, take two"]
    after = sessions.turns(graph, thread())
    assert [t.question for t in after] == ["first", "second, take two"]  # the abandoned branch isn't listed
