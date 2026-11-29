"""How KaveriAsk keeps jobs in Redis (Garnet). One place for every key name.

    kaveriask:queue                  LIST    job ids waiting for a worker (the API pushes on the left, workers take from the right)
    kaveriask:processing:<worker>    LIST    the job a worker is busy with (moved there atomically, so a crash can't lose it)
    kaveriask:job:<id>               HASH    one job: question, status, answer, sources, times ... (expires after a day)
    kaveriask:worker:<name>          STRING  a worker's heartbeat (expires if the worker stops refreshing it)
    kaveriask:stats                  HASH    counters: done, failed, recovered

A job's status goes  queued -> processing -> done | failed   (and back to queued if `recover` rescues it).
"""
import json
import time
import uuid

PREFIX = "kaveriask"
QUEUE = f"{PREFIX}:queue"
STATS = f"{PREFIX}:stats"
JOB_TTL_SECONDS = 24 * 60 * 60
HEARTBEAT_SECONDS = 15


def job_key(job_id: str) -> str:
    """The hash that holds one job."""
    return f"{PREFIX}:job:{job_id}"


def processing_key(worker: str) -> str:
    """The list that holds the job a worker is busy with."""
    return f"{PREFIX}:processing:{worker}"


def heartbeat_key(worker: str) -> str:
    """The key a live worker keeps refreshing."""
    return f"{PREFIX}:worker:{worker}"


def new_job(question: str) -> dict:
    """A new job record, ready to store with HSET."""
    return {"id": uuid.uuid4().hex[:12], "question": question, "status": "queued", "created_at": f"{time.time():.3f}"}


def job_view(fields: dict) -> dict:
    """A job hash as the API returns it: sources decoded from JSON, times as numbers."""
    job = dict(fields)
    if "sources" in job:
        job["sources"] = json.loads(job["sources"])
    for name in ("created_at", "started_at", "finished_at", "seconds"):
        if name in job:
            job[name] = float(job[name])
    if "finished_at" in job:
        job["total_seconds"] = round(job["finished_at"] - job["created_at"], 2)
    return job
