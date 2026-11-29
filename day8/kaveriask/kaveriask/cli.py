"""The KaveriAsk command line.

    python -m kaveriask ping                                   is Garnet (Redis) running?
    python -m kaveriask api [--port 8000] [--sync-provider fake]
    python -m kaveriask worker [--name w1] [--provider fake] [--retriever keyword]
    python -m kaveriask ask "How do I reset my password?"      ask through the API and wait for the answer
    python -m kaveriask loadtest --mode queue -n 20
    python -m kaveriask recover                                put jobs of crashed workers back on the queue
"""
import argparse
import os
import sys
import time

from .config import PROVIDERS, get_settings

API_URL = "http://127.0.0.1:8000"


def _redis(settings):
    import redis

    return redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=3)


def _check_redis(settings) -> None:
    import redis

    try:
        _redis(settings).ping()
    except redis.exceptions.ConnectionError:
        raise SystemExit(f"Can't connect to Garnet (Redis) at {settings.redis_url}. Start it first: day8\\start-garnet.ps1") from None


def cmd_ping(args, settings) -> int:
    _check_redis(settings)
    info = _redis(settings).info("server")
    server = f"Garnet {info['garnet_version']}" if "garnet_version" in info else f"Redis {info.get('redis_version', '?')}"
    print(f"PONG from {server} at {settings.redis_url}")
    return 0


def cmd_api(args, settings) -> int:
    import uvicorn

    _check_redis(settings)
    os.environ["KAVERIASK_SYNC_PROVIDER"] = args.sync_provider or settings.llm_provider
    os.environ["KAVERIASK_SYNC_RETRIEVER"] = args.sync_retriever
    print(f"KaveriAsk API on http://127.0.0.1:{args.port}  (web page: /  API docs: /docs)  Ctrl+C to stop")
    uvicorn.run("kaveriask.api:app_factory", factory=True, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def cmd_worker(args, settings) -> int:
    from .llm import make_llm
    from .rag import load_articles, make_retriever
    from .worker import Worker

    _check_redis(settings)
    print("Loading the retriever..." + (" (the embedding model takes a few seconds)" if args.retriever == "embeddings" else ""))
    retriever = make_retriever(args.retriever, load_articles())
    llm = make_llm(args.provider or settings.llm_provider, settings)
    Worker(_redis(settings), retriever, llm, name=args.name).run(max_jobs=args.max_jobs)
    return 0


def cmd_ask(args, settings) -> int:
    import httpx

    try:
        r = httpx.post(f"{args.url}/ask", json={"question": args.question}, timeout=30)
    except httpx.HTTPError as e:
        raise SystemExit(f"Can't reach the API at {args.url} ({type(e).__name__}). Is `python -m kaveriask api` running?") from None
    r.raise_for_status()
    job_id = r.json().get("job_id")
    print(f"Job {job_id}: {r.json()['status']}", end="", flush=True)
    job = httpx.get(f"{args.url}/jobs/{job_id}", timeout=30).json()
    started = time.time()
    while job["status"] not in ("done", "failed"):
        if time.time() - started > args.timeout:
            print(f"\nStill {job['status']} after {args.timeout}s. Is a worker running? Check http://127.0.0.1:8000/stats")
            return 1
        time.sleep(0.5)
        job = httpx.get(f"{args.url}/jobs/{job_id}", timeout=30).json()
        print(".", end="", flush=True)
    print(f" -> {job['status']}")
    if job["status"] == "failed":
        print(f"Error: {job.get('error')}")
        return 1
    print(f"\n{job['answer']}\n")
    for s in job.get("sources", []):
        print(f"  {s['id']}  {s['score']:.3f}  {s['title']}")
    extra = "  (from the cache)" if job.get("cached") else ""
    print(f"\nModel: {job.get('provider')}   worker: {job.get('worker', '-')}   total: {job.get('total_seconds', '-')}s{extra}")
    return 0


def cmd_loadtest(args, settings) -> int:
    from .loadtest import main as loadtest

    loadtest(args.url, args.mode, args.n)
    return 0


def cmd_recover(args, settings) -> int:
    from .worker import recover

    _check_redis(settings)
    rescued = recover(_redis(settings))
    print(f"Put {len(rescued)} job(s) back on the queue: {', '.join(rescued)}" if rescued else "No jobs held by stopped workers.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kaveriask", description="KaveriAsk: ask the Kaveri Systems helpdesk knowledge base")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("ping", help="check the connection to Garnet (Redis)").set_defaults(func=cmd_ping)

    a = sub.add_parser("api", help="run the web API")
    a.add_argument("--port", type=int, default=8000)
    a.add_argument("--sync-provider", choices=PROVIDERS, help="model for POST /ask/sync (default: LLM_PROVIDER)")
    a.add_argument("--sync-retriever", choices=["embeddings", "keyword"], default="embeddings")
    a.set_defaults(func=cmd_api)

    w = sub.add_parser("worker", help="run a background worker")
    w.add_argument("--name", help="a name for this worker (default: computer name and process id)")
    w.add_argument("--provider", choices=PROVIDERS, help="the model to use (default: LLM_PROVIDER, azure)")
    w.add_argument("--retriever", choices=["embeddings", "keyword"], default="embeddings")
    w.add_argument("--max-jobs", type=int, help="stop after this many jobs")
    w.set_defaults(func=cmd_worker)

    q = sub.add_parser("ask", help="ask a question through the API and wait for the answer")
    q.add_argument("question")
    q.add_argument("--url", default=API_URL)
    q.add_argument("--timeout", type=int, default=120)
    q.set_defaults(func=cmd_ask)

    t = sub.add_parser("loadtest", help="send many questions at once and time them")
    t.add_argument("--mode", choices=["sync", "queue"], required=True)
    t.add_argument("-n", type=int, default=10, help="number of questions (default 10)")
    t.add_argument("--url", default=API_URL)
    t.set_defaults(func=cmd_loadtest)

    sub.add_parser("recover", help="put jobs held by stopped workers back on the queue").set_defaults(func=cmd_recover)
    return p


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = build_parser().parse_args(argv)
    return args.func(args, get_settings())
