"""The KaveriAsk background worker: takes jobs from the queue and answers them, one at a time.

Start as many as you like, each in its own terminal:  python -m kaveriask worker --name w1
Each worker is a separate process, so more workers = more questions answered at the same time.
"""
import json
import os
import socket
import threading
import time

from . import jobs
from .rag import answer_question


class Worker:
    def __init__(self, redis_client, retriever, llm, name: str | None = None):
        """redis_client is a synchronous redis.Redis created with decode_responses=True."""
        self.r = redis_client
        self.retriever = retriever
        self.llm = llm
        self.name = name or f"{socket.gethostname()}-{os.getpid()}"

    def heartbeat(self) -> None:
        """Tell everyone this worker is alive (the key expires if the worker stops)."""
        self.r.set(jobs.heartbeat_key(self.name), self.llm.name, ex=jobs.HEARTBEAT_SECONDS)

    def _keep_heartbeat(self, stop: threading.Event) -> None:
        """Refresh the heartbeat every few seconds, even while a slow model is answering."""
        while not stop.wait(jobs.HEARTBEAT_SECONDS / 3):
            self.heartbeat()

    def process_next(self, timeout: float = 2) -> str | None:
        """Wait up to `timeout` seconds for a job and answer it. Returns the job id, or None if the queue stayed empty."""
        # Atomically move the oldest job id from the queue to this worker's processing list.
        # If the worker dies now, the id is still in Redis, and `recover` can put it back on the queue.
        job_id = self.r.blmove(jobs.QUEUE, jobs.processing_key(self.name), timeout, "RIGHT", "LEFT")
        if job_id is None:
            return None
        key = jobs.job_key(job_id)
        question = self.r.hget(key, "question")
        if question is None:  # the job expired while it waited
            self.r.lrem(jobs.processing_key(self.name), 1, job_id)
            return job_id
        self.r.hset(key, mapping={"status": "processing", "worker": self.name, "started_at": f"{time.time():.3f}"})
        try:
            result = answer_question(question, self.retriever, self.llm)
            self.r.hset(key, mapping={
                "status": "done",
                "answer": result["answer"],
                "sources": json.dumps(result["sources"]),
                "provider": result["provider"],
                "seconds": str(result["seconds"]),
                "finished_at": f"{time.time():.3f}",
            })
            self.r.hincrby(jobs.STATS, "done", 1)
            cached = {"answer": result["answer"], "sources": result["sources"], "provider": result["provider"], "job_id": job_id}
            self.r.set(jobs.cache_key(question), json.dumps(cached), ex=jobs.CACHE_TTL_SECONDS)  # KASK-201
        except Exception as e:  # a failed job must never stop the worker
            self.r.hset(key, mapping={"status": "failed", "error": f"{type(e).__name__}: {e}"[:500],
                                      "finished_at": f"{time.time():.3f}"})
            self.r.hincrby(jobs.STATS, "failed", 1)
        # Only now is the job finished. (Ctrl+C in the middle of a job skips this line: run() gives the job back.)
        self.r.lrem(jobs.processing_key(self.name), 1, job_id)
        return job_id

    def run(self, max_jobs: int | None = None) -> None:
        """Answer jobs until Ctrl+C (or until max_jobs are done)."""
        done = 0
        self.heartbeat()
        stop = threading.Event()
        threading.Thread(target=self._keep_heartbeat, args=(stop,), daemon=True).start()
        print(f"Worker {self.name} ready (model: {self.llm.name}, retriever: {self.retriever.name}). Waiting for jobs... (Ctrl+C to stop)")
        try:
            while max_jobs is None or done < max_jobs:
                job_id = self.process_next()
                if job_id:
                    done += 1
                    job = self.r.hgetall(jobs.job_key(job_id))
                    print(f"  {job_id}  {job.get('status', 'expired'):<6} {job.get('seconds', '-'):>5}s  {job.get('question', '')[:60]}")
        except KeyboardInterrupt:
            print("\nStopping.")
        finally:
            stop.set()
            given_back = requeue(self.r, self.name)  # a job interrupted by Ctrl+C goes back on the queue
            if given_back:
                print(f"Put the unfinished job back on the queue: {', '.join(given_back)}")
            self.r.delete(jobs.heartbeat_key(self.name))
            print(f"Worker {self.name} stopped after {done} job(s).")


def requeue(r, worker: str) -> list[str]:
    """Move the jobs in a worker's processing list back to the front of the queue. Returns their ids."""
    moved = []
    # RIGHT end of the queue = the next job a worker takes, so rescued jobs go first
    while (job_id := r.lmove(jobs.processing_key(worker), jobs.QUEUE, "RIGHT", "RIGHT")) is not None:
        r.hset(jobs.job_key(job_id), mapping={"status": "queued", "recovered_from": worker})
        r.hincrby(jobs.STATS, "recovered", 1)
        moved.append(job_id)
    return moved


def recover(redis_client) -> list[str]:
    """Put jobs held by dead workers (no heartbeat) back on the queue. Returns the ids it put back."""
    r = redis_client
    rescued = []
    for key in list(r.scan_iter(match=f"{jobs.PREFIX}:processing:*")):
        worker = key.rsplit(":", 1)[1]
        if not r.exists(jobs.heartbeat_key(worker)):  # a live worker keeps its job
            rescued += requeue(r, worker)
    return rescued
