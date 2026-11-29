from kaveriask import jobs
from kaveriask.worker import recover


def test_worker_answers_the_oldest_job_first(client, worker):
    first = client.post("/ask", json={"question": "How do I connect to the VPN?"}).json()["job_id"]
    client.post("/ask", json={"question": "Annual leave days?"})
    assert worker.process_next(timeout=0.1) == first
    job = client.get(f"/jobs/{first}").json()
    assert job["status"] == "done" and job["worker"] == "test-worker" and job["provider"] == "fake"
    assert "[KB-001]" in job["answer"] and job["sources"][0]["id"] == "KB-001"
    assert job["total_seconds"] >= 0


def test_empty_queue_returns_none(worker):
    assert worker.process_next(timeout=0.1) is None


def test_a_failing_model_fails_the_job_not_the_worker(client, worker, r):
    class Broken:
        name = "broken"

        def chat(self, messages):
            raise TimeoutError("the model took too long")

    worker.llm = Broken()
    job_id = client.post("/ask", json={"question": "VPN?"}).json()["job_id"]
    worker.process_next(timeout=0.1)
    job = client.get(f"/jobs/{job_id}").json()
    assert job["status"] == "failed" and job["error"] == "TimeoutError: the model took too long"
    assert r.hget(jobs.STATS, "failed") == "1"
    assert r.llen(jobs.processing_key("test-worker")) == 0


def test_recover_puts_back_jobs_of_dead_workers_only(client, r):
    dead = client.post("/ask", json={"question": "Parking?"}).json()["job_id"]
    alive = client.post("/ask", json={"question": "Cafeteria?"}).json()["job_id"]
    # two workers took a job each; only w-alive still has a heartbeat
    r.lmove(jobs.QUEUE, jobs.processing_key("w-dead"), "RIGHT", "LEFT")
    r.lmove(jobs.QUEUE, jobs.processing_key("w-alive"), "RIGHT", "LEFT")
    r.set(jobs.heartbeat_key("w-alive"), "fake", ex=60)
    assert recover(r) == [dead]
    assert r.lrange(jobs.QUEUE, 0, -1) == [dead]
    assert r.lrange(jobs.processing_key("w-alive"), 0, -1) == [alive]
    assert client.get(f"/jobs/{dead}").json()["recovered_from"] == "w-dead"
