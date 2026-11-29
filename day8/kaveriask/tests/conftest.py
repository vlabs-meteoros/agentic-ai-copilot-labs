"""Test fixtures. No Garnet, no model, no network: fakeredis stands in for Redis, FakeLLM and KeywordRetriever for the model."""
import fakeredis
import pytest
from fastapi.testclient import TestClient

from kaveriask.api import create_app
from kaveriask.config import Settings
from kaveriask.llm import FakeLLM
from kaveriask.rag import KeywordRetriever, load_articles
from kaveriask.worker import Worker


@pytest.fixture
def server():
    """One in-memory Redis server, shared by the API (async client) and the workers (sync client)."""
    return fakeredis.FakeServer()


@pytest.fixture
def r(server):
    """A synchronous Redis client, like the worker's."""
    return fakeredis.FakeRedis(server=server, decode_responses=True)


@pytest.fixture
def client(server):
    """The API, with a fake Redis and the fake model for /ask/sync."""
    redis_client = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
    app = create_app(redis_client=redis_client, settings=Settings(fake_llm_seconds=0),
                     sync_provider="fake", sync_retriever="keyword")
    with TestClient(app) as c:
        yield c


@pytest.fixture
def articles():
    return load_articles()


@pytest.fixture
def worker(r, articles):
    """A worker with the keyword retriever and a fake model that answers instantly."""
    return Worker(r, KeywordRetriever(articles), FakeLLM(seconds=0), name="test-worker")
