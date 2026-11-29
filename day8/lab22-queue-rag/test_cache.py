"""KASK-201: answer repeated questions from a cache. The contract for Lab 22, Task 6: copy this file into kaveriask\\tests."""
import hashlib
import json

from kaveriask import jobs

QUESTION = "How do I connect to the VPN?"


def ask_and_answer(client, worker, question=QUESTION) -> str:
    job_id = client.post("/ask", json={"question": question}).json()["job_id"]
    worker.process_next(timeout=0.1)
    return job_id


def test_normalize_question():
    assert jobs.normalize_question("  How do I reset my PASSWORD?? ") == "how do i reset my password"
    assert jobs.normalize_question("VPN\terror   809\n!") == "vpn error 809"
    assert jobs.normalize_question("Parking.") == "parking"


def test_cache_key_is_the_sha256_of_the_normalised_question():
    expected = "kaveriask:cache:" + hashlib.sha256("how do i reset my password".encode("utf-8")).hexdigest()
    assert jobs.cache_key("How do I reset my password?") == expected
    assert jobs.cache_key("  how do I RESET my   password ") == expected
    assert jobs.cache_key("How do I reset my Wi-Fi password?") != expected
    assert jobs.CACHE_TTL_SECONDS == 3600


def test_the_worker_stores_a_done_answer_for_an_hour(client, worker, r):
    job_id = ask_and_answer(client, worker)
    cached = json.loads(r.get(jobs.cache_key(QUESTION)))
    assert cached["job_id"] == job_id
    assert "[KB-001]" in cached["answer"] and cached["sources"][0]["id"] == "KB-001" and cached["provider"] == "fake"
    assert 0 < r.ttl(jobs.cache_key(QUESTION)) <= 3600


def test_a_repeated_question_is_answered_from_the_cache(client, worker, r):
    first = ask_and_answer(client, worker)
    response = client.post("/ask", json={"question": "how do i connect to the vpn"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done" and body["cached"] is True and body["job_id"] != first
    assert r.llen(jobs.QUEUE) == 0  # nothing was queued
    job = client.get(f"/jobs/{body['job_id']}").json()
    original = client.get(f"/jobs/{first}").json()
    assert job["status"] == "done" and job["cached"] is True
    assert job["answer"] == original["answer"] and job["sources"] == original["sources"]
    assert "cached" not in original
    assert 0 < r.ttl(jobs.job_key(body["job_id"])) <= jobs.JOB_TTL_SECONDS


def test_a_new_question_is_still_queued(client, worker):
    ask_and_answer(client, worker)
    response = client.post("/ask", json={"question": "How many days of annual leave do I get?"})
    assert response.status_code == 202 and response.json()["status"] == "queued"


def test_failed_answers_are_not_cached(client, worker, r):
    class Broken:
        name = "broken"

        def chat(self, messages):
            raise TimeoutError("the model took too long")

    worker.llm = Broken()
    ask_and_answer(client, worker)
    assert r.get(jobs.cache_key(QUESTION)) is None
    assert client.post("/ask", json={"question": QUESTION}).status_code == 202


def test_stats_count_cache_hits(client, worker):
    assert client.get("/stats").json()["cache_hits"] == 0
    ask_and_answer(client, worker)
    client.post("/ask", json={"question": QUESTION})
    client.post("/ask", json={"question": QUESTION + "?"})
    stats = client.get("/stats").json()
    assert stats["cache_hits"] == 2 and stats["done"] == 1 and stats["queued"] == 0
