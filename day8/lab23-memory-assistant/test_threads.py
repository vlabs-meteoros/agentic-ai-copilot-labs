"""KC-301: list my saved threads. The contract for Lab 23, Task 6: copy this file into kavericode\\tests."""
from langchain_core.messages import AIMessage, HumanMessage

from kavericode import sessions
from kavericode.cli import Session

from .conftest import thread


def talk(graph, model, name, *requests):
    model.replies += [AIMessage(f"answer to {r}") for r in requests]
    for r in requests:
        graph.invoke({"messages": [HumanMessage(r)]}, thread(name))


def test_no_threads(graph):
    assert sessions.list_threads(graph) == []


def test_one_entry_per_thread_newest_first(graph, model):
    talk(graph, model, "alpha", "Run the tests", "Fix working_days")
    talk(graph, model, "beta", "Add carry_over() from rule 3 of POLICY.md")
    found = sessions.list_threads(graph)
    assert [t.thread_id for t in found] == ["beta", "alpha"]
    alpha = found[1]
    assert alpha.exchanges == 2
    assert alpha.checkpoints == sessions.checkpoint_count(graph, thread("alpha"))
    assert alpha.first_request == "Run the tests"
    assert alpha.updated_at < found[0].updated_at and alpha.updated_at.startswith("20")


def test_a_thread_used_again_moves_to_the_top(graph, model):
    talk(graph, model, "alpha", "first")
    talk(graph, model, "beta", "second")
    talk(graph, model, "alpha", "third")
    assert [t.thread_id for t in sessions.list_threads(graph)] == ["alpha", "beta"]


def test_first_request_is_cut_to_60_characters(graph, model):
    talk(graph, model, "long", "x" * 100)
    assert sessions.list_threads(graph)[0].first_request == "x" * 60


def test_the_threads_command_prints_a_table(graph, model, capsys):
    talk(graph, model, "main", "Run the tests and tell me what fails")
    talk(graph, model, "carry-over", "Add carry_over()")
    Session(graph, model, None, None, "main").command("/threads")
    lines = capsys.readouterr().out.splitlines()
    rows = [line for line in lines if "main" in line or "carry-over" in line]
    assert len(rows) == 2
    assert "carry-over" in rows[0] and "*" not in rows[0]       # newest first
    assert rows[1].split()[0] == "*" and "Run the tests and tell me what fails" in rows[1]


def test_the_threads_command_with_no_threads(graph, model, capsys):
    Session(graph, model, None, None, "main").command("/threads")
    assert "(no saved threads yet)" in capsys.readouterr().out
