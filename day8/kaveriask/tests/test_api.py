from kaveriask import jobs


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_ask_queues_the_question_and_returns_202(client, r):
    response = client.post("/ask", json={"question": "  How do I reset my password?  "})
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued" and body["queue_length"] == 1
    assert r.lrange(jobs.QUEUE, 0, -1) == [body["job_id"]]
    job = r.hgetall(jobs.job_key(body["job_id"]))
    assert job["question"] == "How do I reset my password?" and job["status"] == "queued"
    assert 0 < r.ttl(jobs.job_key(body["job_id"])) <= jobs.JOB_TTL_SECONDS


def test_get_job(client):
    job_id = client.post("/ask", json={"question": "VPN error 809"}).json()["job_id"]
    body = client.get(f"/jobs/{job_id}").json()
    assert body["id"] == job_id and body["status"] == "queued" and isinstance(body["created_at"], float)


def test_unknown_job_is_404(client):
    assert client.get("/jobs/nope").status_code == 404


def test_question_too_short_or_too_long_is_422(client):
    assert client.post("/ask", json={"question": "hi"}).status_code == 422
    assert client.post("/ask", json={"question": "x" * 501}).status_code == 422


def test_stats_counts_queue_and_workers(client, worker):
    for q in ["How do I connect to the VPN?", "Annual leave days?", "Parking at the office?"]:
        client.post("/ask", json={"question": q})
    worker.heartbeat()
    worker.process_next(timeout=0.1)
    stats = client.get("/stats").json()
    expected = {"queued": 2, "processing": 0, "workers": ["test-worker"], "done": 1, "failed": 0, "recovered": 0}
    assert {name: stats[name] for name in expected} == expected


def test_ask_sync_answers_in_the_request(client):
    body = client.post("/ask/sync", json={"question": "How do I connect to the VPN?"}).json()
    assert "[KB-001]" in body["answer"] and body["provider"] == "fake"
