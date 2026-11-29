"""The KaveriAsk web API (FastAPI).

    POST /ask          queue a question; returns 202 and a job id at once          (the queue design)
    GET  /jobs/{id}    a job's status, and its answer when it's done
    GET  /stats        queue length, jobs in progress, live workers, counters
    POST /ask/sync     answer the question in this request                         (the original design)
    GET  /health       is the API responding?
    GET  /             a small web page to ask questions and watch the queue
"""
import json
import os
import time
from pathlib import Path

import redis.asyncio as aioredis
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import jobs
from .config import Settings, get_settings
from .llm import make_llm
from .rag import answer_question, load_articles, make_retriever

STATIC = Path(__file__).parent / "static"


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["How do I connect to the VPN from home?"])


def create_app(redis_client=None, settings: Settings | None = None, sync_provider: str | None = None,
               sync_retriever: str = "embeddings") -> FastAPI:
    """Build the app. Tests pass a fake Redis client; `python -m kaveriask api` uses REDIS_URL."""
    settings = settings or get_settings()
    app = FastAPI(title="KaveriAsk", description="Ask the Kaveri Systems helpdesk knowledge base", version="1.0.0")
    app.state.redis = redis_client or aioredis.from_url(settings.redis_url, decode_responses=True)
    app.state.settings = settings
    app.state.sync_provider = sync_provider or settings.llm_provider
    app.state.sync_retriever = sync_retriever
    app.state.rag = None  # (retriever, llm) for /ask/sync, created on first use

    @app.get("/health")
    async def health() -> dict:
        """Is the API responding? (Doesn't touch Redis or the model.)"""
        return {"status": "ok", "time": round(time.time(), 3)}

    @app.post("/ask", status_code=202)
    async def ask(body: Question):
        """Put the question on the queue. A worker answers it; poll GET /jobs/{id} for the result.
        A question answered in the last hour is answered from the cache at once (200, KASK-201)."""
        r = app.state.redis
        job = jobs.new_job(body.question.strip())
        hit = await r.get(jobs.cache_key(job["question"]))
        if hit is not None:
            cached = json.loads(hit)
            job.update(status="done", answer=cached["answer"], sources=json.dumps(cached["sources"]),
                       provider=cached["provider"], cached="1", finished_at=job["created_at"])
            async with r.pipeline(transaction=True) as pipe:
                pipe.hset(jobs.job_key(job["id"]), mapping=job)
                pipe.expire(jobs.job_key(job["id"]), jobs.JOB_TTL_SECONDS)
                pipe.hincrby(jobs.STATS, "cache_hits", 1)
                pipe.llen(jobs.QUEUE)
                *_, queue_length = await pipe.execute()
            return JSONResponse({"job_id": job["id"], "status": "done", "cached": True, "queue_length": queue_length})
        async with r.pipeline(transaction=True) as pipe:
            pipe.hset(jobs.job_key(job["id"]), mapping=job)
            pipe.expire(jobs.job_key(job["id"]), jobs.JOB_TTL_SECONDS)
            pipe.lpush(jobs.QUEUE, job["id"])
            _, _, queue_length = await pipe.execute()
        return {"job_id": job["id"], "status": "queued", "queue_length": queue_length}

    @app.get("/jobs/{job_id}")
    async def get_job(job_id: str) -> dict:
        """A job's status, and its answer and sources once it's done."""
        fields = await app.state.redis.hgetall(jobs.job_key(job_id))
        if not fields:
            raise HTTPException(status_code=404, detail=f"No job {job_id} (unknown, or expired after a day)")
        return jobs.job_view(fields)

    @app.get("/stats")
    async def stats() -> dict:
        """How busy the system is right now."""
        r = app.state.redis
        processing = 0
        async for key in r.scan_iter(match=f"{jobs.PREFIX}:processing:*"):
            processing += await r.llen(key)
        workers = sorted([key.rsplit(":", 1)[1] async for key in r.scan_iter(match=f"{jobs.PREFIX}:worker:*")])
        counters = await r.hgetall(jobs.STATS)
        return {
            "queued": await r.llen(jobs.QUEUE),
            "processing": processing,
            "workers": workers,
            "done": int(counters.get("done", 0)),
            "failed": int(counters.get("failed", 0)),
            "recovered": int(counters.get("recovered", 0)),
            "cache_hits": int(counters.get("cache_hits", 0)),
        }

    @app.post("/ask/sync")
    async def ask_sync(body: Question) -> dict:
        """Answer the question right here, in the request: retrieve, then call the model, then reply."""
        if app.state.rag is None:
            retriever = make_retriever(app.state.sync_retriever, load_articles())
            app.state.rag = (retriever, make_llm(app.state.sync_provider, app.state.settings))
        retriever, llm = app.state.rag
        return answer_question(body.question.strip(), retriever, llm)

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


def app_factory() -> FastAPI:
    """Used by `python -m kaveriask api` (uvicorn --factory). Reads KAVERIASK_SYNC_PROVIDER / _RETRIEVER set by the CLI."""
    return create_app(sync_provider=os.getenv("KAVERIASK_SYNC_PROVIDER") or None,
                      sync_retriever=os.getenv("KAVERIASK_SYNC_RETRIEVER") or "embeddings")
