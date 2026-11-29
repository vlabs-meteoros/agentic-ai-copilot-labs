# Lab 23: CLI Coding Assistant with Checkpoints and Memory Layers

| | |
|---|---|
| **Duration** | 80 minutes |
| **Topic** | Checkpointing and memory layers: MongoDB checkpointing; short-term, long-term, episodic and semantic memory using Mem0 |
| **You need** | `MONGODB_URI` from your trainer, the Azure values in the labs' `.env` (same as Day 7), GitHub Copilot |
| **Files** | `day8\kavericode` (the assistant), `day8\kaveri-leave` (the project it works on), `day8\start-kavericode.ps1`; `test_threads.py` and `solution\` in this folder |

> [!IMPORTANT]
> This lab is optional. Feel free to explore it whenever you have some free time. You can skip it if your schedule is tight.

## Objectives

* Use a **command-line coding assistant** that reads code, runs tests and edits files with your approval, like Claude Code or Copilot's Agent mode
* See **short-term memory** as LangGraph **checkpoints** in **MongoDB**: continue a conversation later, survive a crash in the middle of an approval, **rewind**
* See **long-term memory** with **Mem0**: **semantic** facts about you and **episodic** summaries of past sessions, shared across conversations
* Tell the memory types apart and decide where a piece of information belongs
* Use Copilot's Agent mode to extend the assistant, against a test contract

## Background: memory layers

A model remembers nothing between calls. Everything an assistant "remembers" is something **your code** stores and puts back into the prompt.

| Memory | Question it answers | Lifetime | In KaveriCode |
|---|---|---|---|
| **Short-term** (working) | What have we said in *this* conversation? | one thread | the messages in the graph state, saved by a **checkpointer** in MongoDB |
| **Semantic** (long-term) | What do I know about *you* and your work? | until deleted | facts Mem0's model extracts from what you say (`learn` step) |
| **Episodic** (long-term) | What happened *last time*? | until deleted | a session summary written by `/end` |
| **Procedural** | *How* do we work in this project? | the project's life | `KAVERICODE.md` in the project (like `copilot-instructions.md` or `CLAUDE.md`) |

A **checkpointer** saves the whole state of the graph after **every step**, per **thread** (conversation). With checkpoints you can continue later,
**pause** for a human and resume (even in another process), and **time-travel**: go back to an earlier checkpoint and take another branch.

```
START -> recall -> agent <-> tools -> ...      recall: put long-term memories in the prompt
                     |                         agent:  the model answers or calls tools (gpt-4.1-mini on Azure)
                     v                         tools:  list_files, read_file, search_code, run_tests, write_file (asks you first)
                   learn -> END                learn:  let Mem0 store new facts from this exchange
```

---

## Task 1: Set up (18 min)

1. In the **labs repository** window, open `.env` and fill in the two Day 8 values (setup added them):

   ```text
   MONGODB_URI=<the connection string your trainer gives you>
   PARTICIPANT_ID=<your first name and VM number, for example asha07>
   ```
   
   Follow [Setup Guide](https://github.com/vlabs-meteoros/agentic-ai-copilot-labs/blob/main/day8/lab23-memory-assistant/setup_guide.md) and repalce env and save it, then:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python setup\verify_env.py --mongo
   powershell -ExecutionPolicy Bypass -File .\day8\start-kavericode.ps1
   ```

2. A new VS Code window opens on `Desktop\kavericode`, the assistant's own code. The project it works on was copied to `Desktop\kaveri-leave`:
   a tiny leave calculator with a `POLICY.md`, a `KAVERICODE.md` (the project rules) and 4 tests. In the KaveriCode window:

   ```powershell
   python -m pytest
   ```
> [!TIP]
> If you encounter any failed tests, copy the failure details and ask GitHub Copilot in Agent Mode to investigate and fix the issue. Run `python -m pytest` again after the fix and verify that all tests pass before proceeding.

**Checkpoint:** verify_env prints `MongoDB connection: OK (MongoDB 8.x); your checkpoints go to database kavericode_<your id>`, and the assistant's tests give `12 passed`.
They need no model, no MongoDB and no network: a scripted fake model, an in-memory checkpointer and a fake memory stand in.

## Task 2: A first conversation (12 min)

> [!IMPORTANT]
> Throughout the lab, enter CLI commands such as /history, /checkpoints, /memories, /threads, /rewind, /forget, /quit, and /end only at the you> prompt.

1. In the KaveriCode window's terminal:

   ```powershell
   python -m kavericode
   ```

   It loads Mem0 and the embedding model (a few seconds), then shows the project, the thread (**main**), where checkpoints go, and `you>`.
2. Type these requests one at a time, and watch the `->` (tool call) and `<-` (result) lines:

   ```text
   Run the tests and tell me which ones fail.
   Fix working_days so that the tests pass. Change only leave.py.
   ```

   For the fix, the assistant shows a **diff** and asks *Apply this change?* Read it, then answer `y`.
3. Type `/history`, then `/checkpoints`.
4. In a **second** terminal of the same window, look at what changed in the project:

   ```powershell
   git -C $env:KAVERICODE_WORKSPACE diff
   ```

**Checkpoint:** `run_tests` reports **3 failed, 1 passed** (all three `working_days` tests). The fix reads `leave.py` (often the tests too), then proposes
`while day <= end:` instead of `while day < end:` (the last day wasn't counted). After `y`, it runs the tests again: **4 passed**.
`/checkpoints` lists **2** exchanges, and says the thread has many more checkpoints in all (more than a dozen): one after **every step** of the graph.

> `write_file` doesn't ask you with `input()` inside the tool. It calls LangGraph's `interrupt()`: the graph **stops**, the checkpointer saves it, and the
> CLI asks you. Your answer **resumes** the graph from that checkpoint. You'll see in Task 3 why that matters.

## Task 3: Checkpoints are durable (12 min)

1. Type `/quit`. Start again: `python -m kavericode`. The header says **(2 earlier exchanges)**. Ask:

   ```text
   Which file did you change earlier, and why?
   ```

2. `/quit`, and start a **different thread**: `python -m kavericode --thread scratch`. Ask the same question. `/quit`.
3. Now without MongoDB: `python -m kavericode --checkpointer memory`. Ask *"What is 2 + 2?"*, `/quit`, and start it again with `--checkpointer memory`.
4. See what MongoDB holds:

   ```powershell
   python -m kavericode.mongo_peek --thread main
   ```

5. **Pause and resume.** Start `python -m kavericode` and ask:

   ```text
   Add a usage example to the docstring of accrued_days.
   ```

   When it asks *Apply this change?*, **don't answer**: kill the terminal with its **trash can** icon. Open a new terminal and run `python -m kavericode` again.

**Checkpoint:** (1) it knows: **leave.py**, `working_days` didn't count the last day. The thread's messages came back from MongoDB. (2) In **scratch** it doesn't
know (a new thread starts empty; it may look at the files and guess, or mention long-term memories). (3) With `--checkpointer memory` the second start shows
**0 earlier exchanges**: the in-memory checkpointer died with the process. (4) Two collections: `checkpoints` (one document per checkpoint, with
`thread_id`, `checkpoint_id`, `parent_checkpoint_id`, the serialized state, and `metadata` such as `step` and `source`) and `checkpoint_writes`.
(5) The new process says *This thread was paused at an approval question last time* and shows the **same diff** again: the pause was saved in MongoDB.
Answer `n` this time: the assistant reports that nothing was written.

> This is how real agents survive restarts, deployments and people who go to lunch in the middle of an approval: the state lives in a database,
> not in the process.

## Task 4: Rewind: time travel (10 min)

1. In the **main** thread, type `/checkpoints`. Find the exchange *Run the tests and tell me which ones fail* (number **1**).
2. `/rewind 1`, then `/history`. Then ask:

   ```text
   Explain what accrued_days does, with one example.
   ```

3. `/checkpoints` again. Then, in the second terminal: `git -C $env:KAVERICODE_WORKSPACE diff --stat`

**Checkpoint:** after `/rewind 1`, `/history` shows only the first exchange: everything after it (the fix, your question about it, the docstring request and your `n`) is gone **from the conversation**.
The new question continues from there, and `/checkpoints` now lists 2 exchanges: *Run the tests...* and *Explain what accrued_days does...*.
The old exchanges are still in MongoDB, on a branch you left (each checkpoint points to its parent). But `git diff` still shows the `working_days` fix:
**rewinding the conversation doesn't undo changes to files**. That's Git's job (Claude Code's `/rewind` can restore both, because it keeps its own file snapshots).

## Task 5: Long-term memory: semantic and episodic (15 min)

1. `/quit`. Start a new thread for a new feature:

   ```powershell
   python -m kavericode --thread carry-over
   ```

2. Tell it how you like tests:

   ```text
   Before we start: I prefer pytest.mark.parametrize for table-style tests, and test names that read like sentences.
   ```

   Look for `(remembered: ...)` after the answer. Then type `/memories`.
3. Ask for the feature:

   ```text
   Add carry_over() for rule 3 of POLICY.md, with tests.
   ```

   Read the diffs (there may be two: `leave.py` and the tests) and approve them. Check the tests it wrote use `parametrize`.
4. Type `/end`. It writes a summary of the session to **episodic** memory and quits.
5. Start **another** new thread and ask:

   ```powershell
   python -m kavericode --thread review
   ```

   ```text
   What did we do in our last session, and how do I like my tests written?
   ```

6. `/memories`. Pick a memory you don't want (or one that's wrong) and delete it: `/forget <the first characters of its id>`. `/quit`.

**Checkpoint:** after step 2, `(remembered: Prefers pytest.mark.parametrize for table-style tests ...)` or similar: Mem0's model **extracted** the fact
(the exact wording varies). `/memories` lists it as **semantic**. In step 3 the tests use `@pytest.mark.parametrize` and descriptive names, because the
`recall` step put your preference into the prompt; `carry_over` caps at **10** and turns a negative balance into **0** (rule 3). Step 4 prints a 2-3 sentence
summary. In step 5, a **new thread with no messages** still answers both: the **episodic** summary and the **semantic** preference come from Mem0, not from the checkpoints.

**Discuss:** where should each of these live? *"Our API returns ISO dates"*, *"Asha is on leave next week"*, *"We fixed the timezone bug on Tuesday"*,
*"Never commit .env"*, *"The customer's card number is ..."*.

> Answers: project convention → **procedural** (`KAVERICODE.md` / `copilot-instructions.md`, reviewed in Git). A fact about a person → **semantic** (with care:
> people's data in memory is personal data). An event → **episodic**. A rule for every session → **procedural**. A card number → **nowhere**: secrets and
> sensitive personal data must never go into memory (the extraction prompt in `memory.py` says so, but check what it actually stored: `/memories`).

## Task 6: List the threads with Agent mode (13 min)

Nobody remembers thread names after a few days. Ticket **KC-301** adds `/threads`.

1. In the KaveriCode window's second terminal:

   ```powershell
   Copy-Item "$HOME\Desktop\agentic-ai-copilot-labs\day8\lab23-memory-assistant\test_threads.py" tests\
   python -m pytest
   ```

   Read `backlog\KC-301-list-threads.md`.
2. **New Chat**, **Agent** mode:

   ```text
   Implement #file:backlog/KC-301-list-threads.md in kavericode/sessions.py and kavericode/cli.py.
   tests/test_threads.py is the contract: make every test pass without changing any test.
   Use only the checkpointer's public API so it works with MongoDB and with the in-memory checkpointer.
   Run python -m pytest until everything passes.
   ```

3. Review the diff. Then run the assistant and type `/threads`.

**Checkpoint:** before: `6 failed, 12 passed` (`AttributeError: module 'kavericode.sessions' has no attribute 'list_threads'`). After: **18 passed**.
`/threads` lists **main**, **scratch**, **carry-over** and **review** (and the in-memory thread is not there: it never reached MongoDB), newest first, with `*` on the
thread you're in. `checkpointer.list(None)` goes through every checkpoint of every thread: fine for a lab, but a real tool would keep a small "threads" collection. Commit.

> Stuck? Compare with `day8\lab23-memory-assistant\solution\` in the labs repository.

## Wrap-up: the same ideas in the tools you use (5 min)

| Idea | KaveriCode | GitHub Copilot in VS Code | Claude Code (trainer demo) |
|---|---|---|---|
| Procedural memory | `KAVERICODE.md` | `.github/copilot-instructions.md`, `*.instructions.md` | `CLAUDE.md` |
| Threads (short-term memory) | `--thread NAME` | chat sessions (history) | `claude --continue`, `claude --resume` |
| Checkpoints and rewind | `/checkpoints`, `/rewind N` (conversation only) | **Restore Checkpoint** in a chat | `/rewind` (conversation and code) |
| Approval before changes | `write_file` + `interrupt()` | **Allow** / **Keep** | permission prompts |
| Long-term memory | Mem0: `/memories`, `/end` | instructions files (and memory features where your organisation enables them) | `CLAUDE.md`, `/memory` |

---

**Day 8 is done.** Next: the trainer leads the **End-User Adoption** discussion.
