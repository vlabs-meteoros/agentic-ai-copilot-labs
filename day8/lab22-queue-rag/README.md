# Lab 22: Queue-based Scalable RAG with Redis and FastAPI

| | |
|---|---|
| **Duration** | 75 minutes |
| **Topic** | Async and scalable RAG: asynchronous processing with Redis/Valkey queues, background workers, and FastAPI scaling |
| **You need** | Setup run today (it installs **Garnet**). The Azure values in the labs' `.env` (same as Day 7). GitHub Copilot |
| **Files** | `day8\kaveriask` (the app), `day8\start-garnet.ps1`, `day8\start-kaveriask.ps1`; `test_cache.py` and `solution\` in this folder |

> [!IMPORTANT]
> This lab is optional. Feel free to explore it whenever you have some free time. You can skip it if your schedule is tight.

## Objectives

* See why an LLM call inside a web request doesn't scale, and what a **blocking call in an async endpoint** does to a FastAPI app
* Put the slow work on a **queue** in a Redis-compatible server, and answer it with **background workers**
* **Scale out** by adding workers, and measure the difference with a load test
* Make the queue **reliable** when a worker crashes
* Use Copilot's Agent mode to add an **answer cache**, against a test contract

## Background: why a queue?

A RAG answer takes 1-5 seconds: most of it is the model. If the web API waits for the model inside the request:

* every waiting request holds a connection (and, done wrong, the whole server: Task 3)
* a burst of 200 questions becomes 200 model calls at once: rate limits (HTTP 429) and timeouts
* a crash or restart loses the questions in flight

With a **queue**, the API only *records* the question and replies at once (**202 Accepted**, with a job id). **Workers**, separate processes,
take jobs one by one, call the model, and store the answer. The client asks for the result later (or is told). Now you can:

| | Synchronous (in the request) | Queue + workers |
|---|---|---|
| API response time | as slow as the model | milliseconds |
| A burst of questions | all hit the model at once | waits in the queue; workers take them at their pace |
| More capacity | more web servers, each also running models | more **workers**, nothing else changes |
| A crash | the request fails | the job is still in Redis: another worker takes it |

**Redis** keeps the queue and the jobs in memory, so it's fast; **Valkey** is its open-source fork, and **Garnet** (Microsoft, open source) speaks the
same protocol. Your VM runs Garnet; the code uses the ordinary `redis` Python package and would work unchanged against Redis or Valkey.

---

## Task 1: Start Garnet and KaveriAsk (8 min)

1. In the **labs repository** window, open a **new terminal** (the **+** in the terminal panel) and start Garnet:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\day8\start-garnet.ps1
   ```

   **Leave this terminal open** for the whole lab. It shows the Garnet logo and *Ready to accept connections*.
2. In the **same labs repository window**, open another terminal using the + button.

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\day8\start-kaveriask.ps1
   ```

   A new VS Code window opens on `Desktop\kaveriask`. If it asks whether you trust the authors, select **Yes**.
3. In the **KaveriAsk** window, open a terminal and run:

   ```powershell
   python -m kaveriask ping
   python -m pytest
   ```

**Checkpoint:** `PONG from Garnet 2.2.14 at redis://localhost:6379/0`, and `15 passed`. The tests don't need Garnet: they use **fakeredis**, an in-memory
stand-in, and a fake model.

> Today you'll have several terminals in the KaveriAsk window. Rename them as you go (right-click the terminal's name > **Rename**): *api*, *w1*, *w2* ...
> Split a terminal with <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>5</kbd> to see two at once.

## Task 2: Tour the design with Copilot (8 min)

Read the diagram at the top of `README.md`. Then **New Chat**, **Ask** mode, one question at a time:

```text
#codebase Follow one question through KaveriAsk: from POST /ask in api.py, through Garnet, to the worker, and back to GET /jobs/{id}.
Name the Redis commands used at each step and the keys they touch.
```

```text
#file:kaveriask/worker.py Why does the worker use BLMOVE into a per-worker "processing" list, instead of a simple BRPOP from the queue?
What would be lost if a worker crashed in each case?
```

```text
#file:kaveriask/api.py Which endpoints are async? What would happen if one of them called a slow, synchronous function?
```

**Checkpoint:** `POST /ask` stores the job as a **hash** (`HSET kaveriask:job:<id>`, with a 1-day `EXPIRE`) and pushes its id on the **list**
`kaveriask:queue` (`LPUSH`), all in one transaction. The worker waits with `BLMOVE` (blocking: no busy polling), answers, `HSET`s the result and
removes the id from its processing list (`LREM`). `GET /jobs/{id}` is an `HGETALL`. With `BRPOP` the id would only exist inside the worker
once taken: if the worker died, the job would be lost. With `BLMOVE` it stays in Redis until the worker says it's finished.
Copilot should notice that `ask_sync` is `async def` but calls slow synchronous code: keep that in mind for Task 3.

## Task 3: The synchronous design under load (12 min)

> [!NOTE]
> **Mini Task: Terminal Switching**
> You will work across multiple VS Code windows and terminals. **Before pasting a command, check which terminal is active and whether it is running a process. If it does not accept your command, switch to another terminal or open one using the **+** button**. Keep running processes uninterrupted and identify where each command belongs.

For load tests you'll use the **fake model**: it waits 1.5 seconds like a real one, quotes the best article, and costs nothing. (Task 5 uses the real one.)

1. In the KaveriAsk window, in a terminal (rename it **api**), start the API with the fake model behind `POST /ask/sync`:

   ```powershell
   python -m kaveriask api --sync-provider fake
   ```

2. Open **http://127.0.0.1:8000/docs** in the browser. Try **POST /ask/sync** with `{"question": "How do I connect to the VPN from home?"}`.
   The first call also loads the embedding model, so it's slow; try a second question.
3. In another terminal, send **8 questions at once**:

   ```powershell
   python -m kaveriask loadtest --mode sync -n 8
   ```

   Note **wall time**, **time until the API responded** and **slowest GET /health**.
4. **Ask** mode: `#file:kaveriask/api.py The load test called GET /health every half second during the sync test, and one call took as long as the whole test. Why?`

**Checkpoint:** about **12 s** of wall time (8 × 1.5 s, one after the other), responses from 1.5 s up to about 12 s, and **GET /health also blocked**
for about 10-12 s. `ask_sync` is an `async def` that calls **blocking** code (`answer_question`: the embedding model, then the model's `time.sleep` or
HTTP call). In an async server everything shares **one event loop**: while that code runs, the loop can't do anything else, not even `/health`.

> Fixes, from small to big: make the endpoint a plain `def` (FastAPI then runs it in a thread pool), or `await run_in_threadpool(...)`; or use
> async clients all the way down. Even then, every request still waits for the model, and a burst still hits the model all at once.
> **The real fix is to take the slow work out of the request**: the queue.

## Task 4: Queue and workers: scale out (15 min)

Keep the API running.

1. New terminal (**w1**): start a worker with the fake model:

   ```powershell
   python -m kaveriask worker --name w1 --provider fake
   ```

   It loads the embedding model and says *Waiting for jobs...*
2. Open **http://127.0.0.1:8000** (the KaveriAsk web page). Ask *"How many days of annual leave do I get?"*. Watch the job go
   **QUEUED → PROCESSING → DONE**, and the counters at the top. The **w1** terminal prints each job it answers.
3. Load test through the queue, with **one** worker. Keep the web page visible while it runs:

   ```powershell
   python -m kaveriask loadtest --mode queue -n 20
   ```

4. Start **two more** workers, each in its own terminal: `--name w2` and `--name w3` (same command as step 1). Wait until each says *Waiting for jobs*,
   then run the same load test again.
5. Fill in the table:

   | Run | Workers | Wall time | Answers per minute | API responded in (max) | Slowest `/health` |
   |---|---|---|---|---|---|
   | Task 3 (sync) | - | | | | |
   | Queue | 1 | | | | |
   | Queue | 3 | | | | |

**Checkpoint:** with one worker, about **30 s** for 20 questions (about 40 answers per minute), but the API responds in **under 0.1 s** and `/health` stays instant:
the queue absorbs the burst. With three workers, about **10-11 s** (about 105-115 per minute): **three times the throughput, with no change to the API**.
On the web page, *Queued* climbs to 20 at once and drains; *Workers* shows 3.

> In production the workers run on other machines (or containers) and scale with the queue length: that's "scale out".
> The limit then moves to the model: Azure OpenAI has a tokens-per-minute quota, and a queue lets you stay under it by capping the number of workers.
> If the VM is short of memory, start workers with `--retriever keyword` (no embedding model).

## Task 5: A real model, and a crash (12 min)

1. Stop **w1, w2 and w3** with <kbd>Ctrl</kbd>+<kbd>C</kbd>. In **w1**, start a worker with the **real** model (the shared Azure gpt-4.1-mini, from `.env`):

   ```powershell
   python -m kaveriask worker --name az1
   ```

2. Ask through the API (a terminal, or the web page):

   ```powershell
   python -m kaveriask ask "My VPN shows error 809. What should I do?"
   python -m kaveriask ask "Can I claim a dinner with a client?"
   python -m kaveriask ask "What is the cafeteria menu on Mars?"
   ```

3. Now a crash. Stop **az1** (<kbd>Ctrl</kbd>+<kbd>C</kbd>). In **w2**, start a *slow* worker (20 seconds per answer):

   ```powershell
   $env:FAKE_LLM_SECONDS = "20"; python -m kaveriask worker --name slow --provider fake
   ```

   Ask a question on the web page. While it says **PROCESSING**, **kill** the worker: click the **trash can** icon of the **w2** terminal
   (that ends the process at once, like a crash). Then, in a free terminal:

   ```powershell
   python -m kaveriask recover
   ```

   Look at the web page's counters, wait **15 seconds**, and run `recover` again. Then start **az1** again (step 1, in **w1**).

**Checkpoint:** step 2 answers cite articles (**[KB-001]** for error 809: switch to the *India-South-443* gateway; **[KB-025]** for the client dinner);
for the Mars question, retrieval still finds the **Cafeteria** article (**KB-029**, score about 0.46: similar words), but the answer should say the articles
don't cover it and suggest a ticket. Retrieval always returns *something*: it's the prompt (*"Answer ONLY from the articles ... say you don't know"*)
that keeps the model honest. `ask` prints the sources with their similarity scores.
After the kill, the job stays **PROCESSING** and *Processing* shows 1. The first `recover` says *No jobs held by stopped workers*: the dead worker's
**heartbeat** key hasn't expired yet. After 15 s it has, and `recover` prints *Put 1 job(s) back on the queue*; **az1** then answers it with the real model.

> <kbd>Ctrl</kbd>+<kbd>C</kbd> is different: the worker catches it and puts its unfinished job back itself (*Put the unfinished job back on the queue*).
> In production a small scheduler runs `recover` every minute. This is **at-least-once** processing: a job may be answered twice (if a "dead" worker was
> only slow), so writing the result must be safe to repeat.

## Task 6: Add an answer cache with Agent mode (18 min)

People ask the same questions all day, and each copy costs a model call. Ticket **KASK-201** adds a cache in Garnet.

1. In the KaveriAsk window:

   ```powershell
   Copy-Item "$HOME\Desktop\agentic-ai-copilot-labs\day8\lab22-queue-rag\test_cache.py" tests\
   python -m pytest
   ```

   Read `backlog\KASK-201-answer-cache.md` (3 minutes).
2. **New Chat**, **Agent** mode:

   ```text
   Implement #file:backlog/KASK-201-answer-cache.md in kaveriask/jobs.py, kaveriask/worker.py and kaveriask/api.py.
   tests/test_cache.py is the contract: make every test pass without changing any test. Keep POST /ask non-blocking.
   Run python -m pytest until everything passes.
   ```

   Read each command before you select **Allow**, and review the diff before you select **Keep**. Find in the result:
   where the cache key is computed, where the worker writes the cache (and that it doesn't for failed jobs), and the `return` that sends **200** on a hit.
3. **Restart** the API (<kbd>Ctrl</kbd>+<kbd>C</kbd>, then the same command) and **az1**: running processes still have the old code.
4. Ask the same question twice, with different capitals and spaces, on the web page or with `ask`. Then:

   ```powershell
   python -m kaveriask loadtest --mode queue -n 20
   python -m kaveriask loadtest --mode queue -n 20
   ```

**Checkpoint:** before the change: `6 failed, 16 passed` (`AttributeError: ... has no attribute 'normalize_question'`). After it: **22 passed**.
The second question shows *from the cache* and comes back at once. The first load test is answered by **az1** (about 10 questions are new, each asked twice: both copies are queued
before the first answer is cached); the second run is all cache hits: wall time well **under a second**, and `/stats` counts `cache_hits`. Commit.

> A cache trades **freshness** for speed and cost: if an article changes, cached answers are wrong for up to an hour. The ticket accepts that;
> a real system also clears the cache when the knowledge base is updated. A *semantic* cache (similar, not equal, questions) is the next step.

## Task 7 (optional): A local model with Ollama

If your trainer has set up Ollama on your VM (or you have it on your own machine): `ollama pull qwen2.5:1.5b`, then start a worker with
`--provider ollama`. Same queue, same API: only the worker changes. Compare its answers and its time per job with **az1**.

## Clean up

Stop the workers and the API (<kbd>Ctrl</kbd>+<kbd>C</kbd>), then Garnet in the labs window. Garnet's data is gone when it stops.

> Stuck? Compare with `day8\lab22-queue-rag\solution\` in the labs repository (the three changed files and the test). It's **one** good answer, not the only one.

---

**Next:** [Lab 23: CLI Coding Assistant with Checkpoints and Memory Layers](../lab23-memory-assistant/README.md)
