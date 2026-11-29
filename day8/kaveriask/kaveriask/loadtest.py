"""A small load test: many people ask questions at the same moment.

    python -m kaveriask loadtest --mode sync  -n 8     # every request waits for its answer (POST /ask/sync)
    python -m kaveriask loadtest --mode queue -n 20    # requests are queued (POST /ask), then polled (GET /jobs/{id})

While the questions are in flight, it also calls GET /health every half second, to see whether the API still responds.
"""
import asyncio
import statistics
import time

import httpx

QUESTIONS = [
    "How do I connect to the VPN from home?",
    "I forgot my password. What should I do?",
    "How many days of annual leave do I get?",
    "Can I work from home on Fridays?",
    "How do I claim my travel expenses?",
    "Which Wi-Fi network should guests use?",
    "How do I get a GitHub Copilot licence?",
    "What should I do with a phishing email?",
    "When can I get a new laptop?",
    "How do I book a meeting room?",
]


async def _health_probe(client: httpx.AsyncClient, stop: asyncio.Event, latencies: list[float]) -> None:
    while not stop.is_set():
        started = time.perf_counter()
        try:
            await client.get("/health", timeout=120)
            latencies.append(time.perf_counter() - started)
        except httpx.HTTPError:
            latencies.append(float("inf"))
        try:
            await asyncio.wait_for(stop.wait(), timeout=0.5)
        except asyncio.TimeoutError:
            pass


async def _one_sync(client: httpx.AsyncClient, question: str) -> dict:
    started = time.perf_counter()
    r = await client.post("/ask/sync", json={"question": question}, timeout=600)
    elapsed = time.perf_counter() - started
    return {"ok": r.status_code == 200, "respond": elapsed, "total": elapsed}


async def _one_queued(client: httpx.AsyncClient, question: str) -> dict:
    started = time.perf_counter()
    r = await client.post("/ask", json={"question": question}, timeout=60)
    respond = time.perf_counter() - started
    if r.status_code not in (200, 202):
        return {"ok": False, "respond": respond, "total": respond}
    body = r.json()
    job_id = body.get("job_id") or body.get("id")
    status = body.get("status")
    while status not in ("done", "failed"):
        await asyncio.sleep(0.3)
        status = (await client.get(f"/jobs/{job_id}", timeout=60)).json().get("status")
    return {"ok": status == "done", "respond": respond, "total": time.perf_counter() - started}


async def run(url: str, mode: str, n: int) -> dict:
    """Send n questions at once; return the timings."""
    async with httpx.AsyncClient(base_url=url) as client:
        try:
            await client.get("/health", timeout=10)
        except httpx.HTTPError as e:
            raise SystemExit(f"Can't reach the API at {url} ({type(e).__name__}). Is `python -m kaveriask api` running?") from None
        stop, health = asyncio.Event(), []
        probe = asyncio.create_task(_health_probe(client, stop, health))
        one = _one_sync if mode == "sync" else _one_queued
        started = time.perf_counter()
        results = await asyncio.gather(*(one(client, QUESTIONS[i % len(QUESTIONS)]) for i in range(n)))
        wall = time.perf_counter() - started
        stop.set()
        await probe
    return {"mode": mode, "n": n, "wall": wall, "results": results, "health": health}


def report(t: dict) -> None:
    """Print the timings as a small table."""
    results = t["results"]
    respond = [r["respond"] for r in results]
    total = [r["total"] for r in results]
    ok = sum(r["ok"] for r in results)
    print(f"\n  Mode: {t['mode']}    questions: {t['n']}    answered: {ok}    failed: {t['n'] - ok}")
    print(f"  Wall time, first question sent to last answer: {t['wall']:6.1f} s")
    print(f"  Answers per minute:                            {ok / t['wall'] * 60:6.1f}")
    print(f"  Time until the API responded (avg / max):      {statistics.mean(respond):6.2f} s / {max(respond):.2f} s")
    print(f"  Time until the answer was ready (avg / max):   {statistics.mean(total):6.2f} s / {max(total):.2f} s")
    if t["health"]:
        print(f"  Slowest GET /health while this ran:            {max(t['health']):6.2f} s   ({len(t['health'])} checks)")


def main(url: str, mode: str, n: int) -> None:
    print(f"Sending {n} questions at once to {url} ({'POST /ask/sync' if mode == 'sync' else 'POST /ask, then GET /jobs/{id}'})...")
    report(asyncio.run(run(url, mode, n)))
