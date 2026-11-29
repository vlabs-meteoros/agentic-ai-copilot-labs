# Day 8 Labs: Async and Scalable RAG, Checkpointing and Memory Layers

Today you scale a RAG service with a **queue** and **background workers**, then use a **command-line coding assistant** that remembers:
**checkpoints** in MongoDB for each conversation, and **long-term memory** with Mem0 across conversations.
The day ends with a trainer-led discussion on **end-user adoption** (no lab).

> [!IMPORTANT]
> **[lab22-queue-rag](lab22-queue-rag)** and **[lab23-memory-assistant](lab23-memory-assistant)** are optional. Feel free to explore them whenever you have some free time. You can skip them if your schedule is tight.

## Before you start (10 min, do this first)

In a VS Code terminal at the repository root:

```powershell
git pull
powershell -ExecutionPolicy Bypass -File .\setup\setup-windows.ps1
```

Day 8 adds a few Python packages (`redis`, `fakeredis`, `pymongo`, `langgraph-checkpoint-mongodb`, `mem0ai`) and installs **Garnet**, Microsoft's open-source
Redis-compatible server, with the **.NET 10 runtime** it needs (about 65 MB, for your user only: no admin rights needed).
There's no `-Prefetch` today. The script takes 3-5 minutes and keeps your `.venv` and `.env`.

Setup adds two new settings to your `.env`: `MONGODB_URI` and `PARTICIPANT_ID`. You fill them in at the start of Lab 23.

Setup ends with the environment check: the `Garnet` line should be `[ OK ]` (*not running now* is fine: you start it in Lab 22).

## Labs

| # | Lab | Topic it supports | Time | Needs |
|---|---|---|---|---|
| 22 | [Queue-based Scalable RAG with Redis and FastAPI](lab22-queue-rag/README.md) | Async and scalable RAG: queues, background workers, FastAPI scaling | 75 min | Garnet, Azure values in `.env`, Copilot |
| 23 | [CLI Coding Assistant with Checkpoints and Memory Layers](lab23-memory-assistant/README.md) | Checkpointing and memory layers: MongoDB, Mem0 | 70 min | `MONGODB_URI` from your trainer, Azure values in `.env`, Copilot |

The trainer also shows a demo: [a local Ollama + FastAPI AI app](demo-ollama-fastapi/README.md).

## How the labs connect

```
Lab 22  KaveriAsk: the helpdesk knowledge base (from Day 2) as a RAG service
          |   POST /ask -> queue in Garnet -> workers (1, then 3) -> answer;  load tests: sync vs queue, 1 vs 3 workers
          |   a worker crash and recover;  then an answer cache with Copilot Agent mode
          |                                    (your copy in Desktop\kaveriask; Garnet runs in a labs-window terminal)
Lab 23  KaveriCode: a terminal coding assistant (LangGraph) working on a small project (Desktop\kaveri-leave)
              short-term memory: checkpoints in MongoDB (continue, pause for approval, rewind)
              long-term memory:  Mem0 (semantic facts, episodic summaries);  then /threads with Copilot Agent mode
```

If a copy gets into a mess:

```powershell
powershell -ExecutionPolicy Bypass -File .\day8\start-kaveriask.ps1 -Reset                   # a fresh KaveriAsk
powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1 -Reset                  # fresh KaveriCode and KaveriLeave
powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1 -Reset -ProjectOnly     # a fresh KaveriLeave only
```

Run these from the labs repository window, after stopping what runs from the copy (<kbd>Ctrl</kbd>+<kbd>C</kbd>, `/quit`) and closing its window
(**File > Close Window**): Windows can't move a folder that is in use. `-Reset` keeps your old copy as `<name>-old-<date-time>`.

## VS Code windows today

| Window | Folder | Used in |
|---|---|---|
| **Labs repository** | `Desktop\agentic-ai-copilot-labs` | Garnet's terminal (Lab 22), the start scripts, `.env` |
| **KaveriAsk** | `Desktop\kaveriask` (created in Lab 22, Task 1) | Lab 22: the API, the workers, the load tests |
| **KaveriCode** | `Desktop\kavericode` (created in Lab 23, Task 1) | Lab 23: the assistant (it works on `Desktop\kaveri-leave`) |

The terminals in the KaveriAsk and KaveriCode windows already use the labs' Python: no activation needed there.

## Tips for the day

* **Name your terminals** (right-click > **Rename**): Lab 22 runs Garnet, an API and up to three workers at once.
* Code changes reach a running API or worker only after you **restart** it (<kbd>Ctrl</kbd>+<kbd>C</kbd>, then the same command).
* In KaveriCode, **read every diff** before you answer `y`, like Copilot's **Keep**. `git -C $env:KAVERICODE_WORKSPACE diff` shows what changed in the project.
* In Agent mode, read every command before you select **Allow**, and review every diff before you select **Keep**. Run the tests after every change.
* **Commit** after every task that ends green (Source Control, sparkle for the message).
