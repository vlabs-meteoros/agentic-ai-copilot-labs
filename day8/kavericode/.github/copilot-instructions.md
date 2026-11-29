# KaveriCode: instructions for GitHub Copilot

## About the project
- KaveriCode is a terminal coding assistant built with LangGraph (`agent.py`: recall -> agent <-> tools -> learn).
- Short-term memory: a LangGraph checkpointer (`MongoDBSaver` in the lab, `InMemorySaver` in the tests) saves the state after every step,
  per thread. `sessions.py` has the helpers for threads and checkpoints (`turns`, `branch`, `checkpoint_count`).
- Long-term memory: Mem0, wrapped by `LongTermMemory` in `memory.py`. `cli.py` is the terminal loop and the /commands.
- New work is described in `backlog/` (one Markdown ticket per feature). The ticket is the source of truth.

## Running things (Windows, PowerShell)
- The terminals in this VS Code window already use the labs' Python environment.
- Run the tests with `python -m pytest`. They use a scripted fake model, `InMemorySaver` and a fake memory: no network, no MongoDB.
- Run the assistant with `python -m kavericode` (it works on the folder in `KAVERICODE_WORKSPACE`).

## Rules for code
- Python 3.10 or later. Use the checkpointer's public API (`list`, `get_tuple`, `graph.get_state`, `graph.get_state_history`),
  so the code works with both MongoDB and the in-memory checkpointer. Don't query MongoDB collections directly (except in `mongo_peek.py`).
- Keep the CLI thin: logic goes in `sessions.py` or `memory.py`, printing in `cli.py`.
- Tests use the fixtures in `tests/conftest.py` (`graph`, `model`, `memory`, `checkpointer`, `workspace`). Never edit an existing test to make it pass.
- Give every new function a one-line docstring and type hints.
