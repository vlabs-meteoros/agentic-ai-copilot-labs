# KaveriAsk: instructions for GitHub Copilot

## About the project
- KaveriAsk answers questions about the Kaveri Systems helpdesk knowledge base (`data/helpdesk_kb.json`) with RAG.
- Design: the FastAPI app (`api.py`) puts jobs on a queue in Garnet, a Redis-compatible server; background workers (`worker.py`)
  take jobs, run `answer_question()` (`rag.py`) and write the result back. Every Redis key name is in `jobs.py`.
- The API is async and uses `redis.asyncio`; the worker is synchronous and uses `redis.Redis`. Both use `decode_responses=True`.
- New work is described in `backlog/` (one Markdown ticket per feature, with exact examples). The ticket is the source of truth.

## Running things (Windows, PowerShell)
- The terminals in this VS Code window already use the labs' Python environment.
- Garnet must be running (started from the labs repository with `day8\start-garnet.ps1`). Check with `python -m kaveriask ping`.
- Run the tests with `python -m pytest`. They use fakeredis, a fake model and no network. Run them after every change.
- Code changes take effect only after restarting the API (`python -m kaveriask api`) and the workers.

## Rules for code
- Python 3.10 or later. Allowed packages: fastapi, pydantic, uvicorn, redis, httpx, openai, python-dotenv, sentence-transformers, numpy.
- Key names only through the helpers and constants in `jobs.py`. Store Redis hash fields as strings; lists/dicts as JSON.
- Never block the API's event loop: no `time.sleep`, model calls or other slow synchronous work inside an `async def` endpoint.
- A failing job must never stop a worker: record the error on the job.
- Tests use the fixtures in `tests/conftest.py` (`client`, `r`, `worker`, `articles`). Never edit an existing test to make it pass.
- Give every new function a one-line docstring and type hints.
