# KaveriCode

A small coding assistant for the terminal, built with LangGraph, with **short-term memory** (checkpoints in MongoDB) and **long-term memory** (Mem0).
It works on one project folder (the *workspace*: `KAVERICODE_WORKSPACE`, set to `Desktop\kaveri-leave` in the lab).

```
START -> recall -> agent <-> tools        recall: long-term memories for this request (Mem0)
                     |                    agent:  the model (Azure OpenAI gpt-4.1-mini) answers or calls tools
                     v                    tools:  list_files, read_file, search_code, run_tests, write_file (needs your approval)
                   learn -> END           learn:  Mem0 picks out facts worth keeping from the exchange
```

The checkpointer saves the graph's state after **every step**, per **thread**. That's what lets you quit and continue later,
pause at an approval question, and rewind.

```powershell
python -m kavericode                        # continue the thread "main"
python -m kavericode --thread carry-over    # another conversation
python -m kavericode --checkpointer memory  # checkpoints in this process only: gone when you quit
python -m kavericode --no-memory            # no long-term memory
python -m kavericode.mongo_peek --thread main   # look at the checkpoint documents in MongoDB
python -m pytest
```

Inside the assistant: `/help`, `/history`, `/checkpoints`, `/rewind N`, `/threads`, `/memories`, `/remember TEXT`, `/forget ID`, `/end`, `/quit`.

## Memory types

| Memory | What | Where |
|---|---|---|
| Short-term (working) | this thread's messages and tool results | graph state, saved by `MongoDBSaver` in your database `kavericode_<PARTICIPANT_ID>` |
| Semantic (long-term) | facts and preferences about you | Mem0 (`type` = `semantic`), extracted by the model in the `learn` step |
| Episodic (long-term) | what happened in earlier sessions | Mem0 (`type` = `episodic`), a summary saved by `/end` |
| Procedural | how to work in this project | `KAVERICODE.md` in the workspace, read when the assistant starts |

Mem0 keeps its data on this computer, in `%USERPROFILE%\.kavericode\<participant id>` (a local Qdrant vector store and a SQLite history).

## Files

```
kavericode/config.py      settings: MONGODB_URI, PARTICIPANT_ID, KAVERICODE_WORKSPACE, the Azure values
kavericode/llm.py         the chat model (ChatOpenAI on the Azure OpenAI v1 API)
kavericode/tools.py       the five tools, kept inside the workspace; write_file pauses for approval (interrupt)
kavericode/agent.py       the graph: recall, agent, tools, learn; the system prompt; the session summary
kavericode/memory.py      LongTermMemory: Mem0 with Azure OpenAI and the local embedding model
kavericode/sessions.py    the checkpointer, threads and checkpoints (turns, branch)
kavericode/cli.py         the terminal loop and the /commands
kavericode/mongo_peek.py  shows what's in your MongoDB database
backlog/                  feature tickets
tests/                    pytest tests: a scripted fake model, an in-memory checkpointer, a fake memory; no network
```
