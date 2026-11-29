# KC-301: List my saved threads

**Why.** Every `--thread NAME` is a separate conversation, saved in MongoDB. After a few days nobody remembers the names,
so people start new threads instead of continuing old ones (and lose the context).

**What.**

1. A new function in `kavericode/sessions.py`:

   ```python
   def list_threads(graph) -> list[ThreadInfo]:
   ```

   It finds every thread that has checkpoints in `graph.checkpointer` (with `checkpointer.list(None)`: it works for MongoDB and
   for the in-memory checkpointer the tests use) and returns one `ThreadInfo` per thread, **newest first** (by the time of the thread's newest checkpoint).

2. `ThreadInfo` is a dataclass in `sessions.py` with these fields:

   | Field           | Type  | Value                                                                                       |
   |-----------------|-------|---------------------------------------------------------------------------------------------|
   | `thread_id`     | `str` | the thread's name                                                                           |
   | `checkpoints`   | `int` | how many checkpoints the thread has (the same number as `checkpoint_count`)                 |
   | `exchanges`     | `int` | how many completed exchanges lead to the thread's current state (the same as `len(turns(...))`) |
   | `updated_at`    | `str` | the `ts` of the thread's newest checkpoint (ISO 8601, as the checkpointer stores it)        |
   | `first_request` | `str` | the first `HumanMessage` in the thread's current state, cut to 60 characters (`""` if none) |

3. The `/threads` command in `cli.py` prints them as a table, newest first, and marks the thread you're in with `*`:

   ```text
        thread        exchanges  checkpoints  last saved (UTC)     first request
     *  main                  3           22  2026-12-01 10:41:07  Run the tests and tell me what fails
        carry-over            1            5  2026-12-01 10:12:55  Add carry_over() from rule 3 of POLICY.md
   ```

   With no threads at all: `  (no saved threads yet)`.

**Not in scope.** Deleting or renaming threads (the checkpointer has `delete_thread`: a later ticket).

**Done when** `tests/test_threads.py` passes, the other tests still pass, and `/threads` lists your threads from MongoDB.
