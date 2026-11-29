# KASK-201: Answer repeated questions from a cache

**Why.** Many people ask the same thing ("How do I reset my password?"). Today every copy goes through the queue and costs a model call
(1-5 seconds and tokens on the shared Azure deployment). The helpdesk knowledge base changes at most once a day, so an answer stays good for an hour.

**What.**

1. **Same question, same key.** Two questions are "the same" after normalising: lower case, runs of spaces/tabs/newlines become one space,
   and spaces and `?`, `!`, `.` are removed from both ends.
   * `jobs.normalize_question("  How do I reset my PASSWORD?? ")` returns `"how do i reset my password"`
   * `jobs.cache_key(question)` returns `"kaveriask:cache:"` + the SHA-256 hex digest of the normalised question (UTF-8)
   * `jobs.CACHE_TTL_SECONDS = 3600`
2. **The worker fills the cache.** When a job ends `done`, the worker stores a JSON object under `cache_key(question)`, with an expiry of
   `CACHE_TTL_SECONDS`:
   `{"answer": ..., "sources": [...], "provider": ..., "job_id": <the job that produced it>}`.
   Failed jobs are **never** cached.
3. **The API reads the cache.** `POST /ask` looks up the cache first.
   * **Hit:** don't queue anything. Store a job anyway (so `GET /jobs/{id}` works as usual), already finished:
     `status` `done`, the cached `answer`, `sources` (JSON, like the worker does), `provider`, `cached` = `"1"`, `finished_at` = `created_at`,
     with the same expiry as other jobs. Reply **200** with `{"job_id": ..., "status": "done", "cached": true, "queue_length": <current length>}`.
     Add 1 to the `cache_hits` counter in `kaveriask:stats`.
   * **Miss:** exactly as today (202, `cached` not set).
4. **`GET /jobs/{id}`** returns `"cached": true` for a cache hit (a boolean, not `"1"`), and no `cached` field otherwise.
5. **`GET /stats`** has a new field `cache_hits` (0 when there were none). All the existing fields stay.

**Not in scope.** Clearing the cache when the knowledge base changes (the one-hour expiry handles it for now), and "similar" questions
(a semantic cache: a later ticket).

**Done when** `tests/test_cache.py` passes, all the other tests still pass, and asking the same question twice in the web page shows
*from the cache* the second time, at once.
