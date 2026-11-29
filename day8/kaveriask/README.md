# KaveriAsk

Ask the Kaveri Systems helpdesk knowledge base (36 articles: IT, HR, Finance, Facilities, Security). Questions go on a **queue** in
Garnet (a Redis-compatible server); **background workers** answer them with retrieval-augmented generation (RAG); the **API** (FastAPI)
only queues questions and reports results, so it always answers at once.

```
 browser / load test                              Garnet (Redis protocol)                     workers (1, 2, 3 ... processes)
 POST /ask {question}  --> API --> LPUSH  kaveriask:queue  [id3, id2, id1]  --> BLMOVE -->  retrieve -> prompt -> model
 GET /jobs/{id}        <-- API <-- HGETALL kaveriask:job:<id>  <------------------- HSET status, answer, sources
```

```powershell
python -m kaveriask ping                                 # is Garnet running?
python -m kaveriask api                                  # the API and web page on http://127.0.0.1:8000 (Ctrl+C to stop)
python -m kaveriask worker --name w1                     # a worker (start as many as you like, one per terminal)
python -m kaveriask ask "How do I connect to the VPN?"   # ask through the API and wait
python -m kaveriask loadtest --mode queue -n 20          # 20 questions at once
python -m kaveriask recover                              # put jobs of crashed workers back on the queue
python -m pytest
```

| Option | Where | What it does |
|---|---|---|
| `--provider azure\|ollama\|fake` | `worker` | The model. Default: `LLM_PROVIDER` in `.env` (`azure`: the shared gpt-4.1-mini). `fake` waits `FAKE_LLM_SECONDS` (1.5) and quotes the first article: free, for load tests |
| `--retriever embeddings\|keyword` | `worker` | `embeddings` (default): semantic search with all-MiniLM-L6-v2. `keyword`: word overlap, starts instantly |
| `--sync-provider` | `api` | The model for `POST /ask/sync` (the original design that answers inside the request) |

## Files

```
kaveriask/config.py    settings from .env: REDIS_URL, LLM_PROVIDER, FAKE_LLM_SECONDS, OLLAMA_*
kaveriask/rag.py       the knowledge base, the two retrievers, the prompt, answer_question()
kaveriask/llm.py       the models: Azure OpenAI, Ollama (same API), and a fake one
kaveriask/jobs.py      every Redis key name, and how a job is stored
kaveriask/api.py       the FastAPI app: /ask, /jobs/{id}, /stats, /ask/sync, /health, the web page
kaveriask/worker.py    the worker loop, its heartbeat, and recover()
kaveriask/loadtest.py  the load test
kaveriask/static/      the web page
data/                  helpdesk_kb.json
backlog/               feature tickets
tests/                 pytest tests: fakeredis instead of Garnet, a fake model, no network
```
