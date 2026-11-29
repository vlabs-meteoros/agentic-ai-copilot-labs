"""Threads and checkpoints: the short-term memory, saved by a LangGraph checkpointer.

A **thread** is one conversation (`--thread NAME`). After every step of the graph, the checkpointer saves a **checkpoint**:
the whole state (all messages so far) plus where the graph is. With MongoDB, they're documents in your database:

    checkpoints         one document per checkpoint  (thread_id, checkpoint_id, the state, metadata: step, source)
    checkpoint_writes   the pending writes of a step (what a node produced before the next checkpoint)
"""
from dataclasses import dataclass

from langchain_core.messages import AIMessage, HumanMessage


def make_checkpointer(kind: str, settings):
    """'mongo' (the shared Atlas cluster, your own database) or 'memory' (in this process only: gone when you quit)."""
    if kind == "memory":
        from langgraph.checkpoint.memory import InMemorySaver

        return InMemorySaver()
    if not settings.mongodb_uri:
        raise SystemExit("MONGODB_URI is not set in the labs' .env (your trainer has it). To try without it: --checkpointer memory")
    from langgraph.checkpoint.mongodb import MongoDBSaver
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError

    client = MongoClient(settings.mongodb_uri, appname="kavericode", serverSelectionTimeoutMS=10000)
    try:
        client.admin.command("ping")
    except PyMongoError as e:
        raise SystemExit(f"Can't reach MongoDB ({type(e).__name__}: {str(e)[:200]}). Check MONGODB_URI, "
                         "or try without it: --checkpointer memory") from None
    return MongoDBSaver(client, db_name=settings.mongodb_db)


@dataclass
class Turn:
    number: int          # 1 = the first exchange in the thread
    config: dict         # the checkpoint's config: pass it to the graph to continue from this point
    checkpoint_id: str
    created_at: str
    question: str
    answer: str


def branch(graph, config: dict) -> list:
    """The checkpoints that led to `config`'s checkpoint (the newest one if config has no checkpoint_id), oldest first.

    After a rewind, the thread also keeps the checkpoints of the abandoned branch; following the parents skips them."""
    thread_only = {"configurable": {"thread_id": config["configurable"]["thread_id"]}}
    by_id = {s.config["configurable"]["checkpoint_id"]: s for s in graph.get_state_history(thread_only)}
    chain = []
    current = graph.get_state(config) if by_id else None
    while current is not None:
        chain.append(current)
        parent = current.parent_config
        current = by_id.get(parent["configurable"]["checkpoint_id"]) if parent else None
    chain.reverse()
    return chain


def turns(graph, config: dict) -> list[Turn]:
    """The completed exchanges that led here, oldest first: one per checkpoint where the graph had finished (nothing left to run)."""
    ends = [s for s in branch(graph, config) if not s.next and s.values.get("messages")]
    result = []
    for number, snap in enumerate(ends, start=1):
        messages = snap.values["messages"]
        question = next((m.content for m in reversed(messages) if isinstance(m, HumanMessage)), "")
        answer = next((m.content for m in reversed(messages) if isinstance(m, AIMessage) and m.content), "")
        result.append(Turn(number, snap.config, snap.config["configurable"]["checkpoint_id"], snap.created_at or "",
                           question, answer))
    return result


def checkpoint_count(graph, config: dict) -> int:
    """How many checkpoints the thread has (every step of every exchange)."""
    return sum(1 for _ in graph.get_state_history(config))


@dataclass
class ThreadInfo:
    thread_id: str
    checkpoints: int
    exchanges: int
    updated_at: str
    first_request: str


def list_threads(graph) -> list[ThreadInfo]:
    """Every thread with checkpoints, newest first (KC-301)."""
    counts: dict[str, int] = {}
    newest: dict[str, str] = {}
    for saved in graph.checkpointer.list(None):
        thread_id = saved.config["configurable"]["thread_id"]
        counts[thread_id] = counts.get(thread_id, 0) + 1
        newest[thread_id] = max(newest.get(thread_id, ""), saved.checkpoint["ts"])
    threads = []
    for thread_id, count in counts.items():
        config = {"configurable": {"thread_id": thread_id}}
        messages = graph.get_state(config).values.get("messages", [])
        first = next((m.content for m in messages if isinstance(m, HumanMessage)), "")
        threads.append(ThreadInfo(thread_id, count, len(turns(graph, config)), newest[thread_id], first[:60]))
    return sorted(threads, key=lambda t: t.updated_at, reverse=True)
