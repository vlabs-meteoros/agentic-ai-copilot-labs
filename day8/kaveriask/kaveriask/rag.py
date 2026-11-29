"""Retrieval-augmented generation (RAG) over the Kaveri Systems helpdesk knowledge base.

retrieve: find the articles closest to the question  ->  augment: put them in the prompt  ->  generate: ask the model
"""
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from .config import KB_PATH

SYSTEM_PROMPT = (
    "You are the Kaveri Systems helpdesk assistant. Answer ONLY from the knowledge base articles in the user message. "
    "Cite the article ids you used in square brackets, for example [KB-004]. "
    "If the articles don't answer the question, say you don't know and suggest raising a helpdesk ticket. "
    "Answer in at most 100 words."
)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    category: str
    text: str


def load_articles(path: Path = KB_PATH) -> list[Article]:
    """Read the knowledge base articles from a JSON file."""
    return [Article(a["id"], a["title"], a["category"], a["text"]) for a in json.loads(path.read_text(encoding="utf-8"))]


class EmbeddingRetriever:
    """Semantic search: the question and every article become vectors; the closest articles win (cosine similarity)."""

    name = "embeddings"

    def __init__(self, articles: list[Article], model_name: str = EMBEDDING_MODEL):
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # no progress bar when the model loads
        logging.getLogger("huggingface_hub.utils._http").setLevel(logging.ERROR)  # no "unauthenticated requests" note
        from sentence_transformers import SentenceTransformer  # slow import (PyTorch): only when this retriever is used

        self.articles = articles
        self.model = SentenceTransformer(model_name)
        self.vectors = self.model.encode([f"{a.title}. {a.text}" for a in articles], normalize_embeddings=True)

    def search(self, question: str, k: int = 3) -> list[tuple[Article, float]]:
        """The k articles most similar to the question, with their scores."""
        q = self.model.encode([question], normalize_embeddings=True)[0]
        scores = self.vectors @ q
        best = scores.argsort()[::-1][:k]
        return [(self.articles[i], float(scores[i])) for i in best]


class KeywordRetriever:
    """Word-overlap search: no model to load. Used by the tests, and by workers started with --retriever keyword."""

    name = "keyword"

    def __init__(self, articles: list[Article]):
        self.articles = articles
        self.words = [set(_words(f"{a.title} {a.text}")) for a in articles]

    def search(self, question: str, k: int = 3) -> list[tuple[Article, float]]:
        """The k articles sharing the most words with the question."""
        q = set(_words(question))
        scored = [(a, len(q & w) / (len(q) or 1)) for a, w in zip(self.articles, self.words, strict=True)]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]


STOP_WORDS = {"the", "and", "for", "how", "what", "where", "when", "which", "who", "can", "does", "with", "from", "you", "your", "are", "our"}


def _words(text: str) -> list[str]:
    """Lower-case words, without short and common ones, cut to 4 letters (a crude stemmer: parking -> park)."""
    return [w[:4] for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOP_WORDS]


def make_retriever(kind: str, articles: list[Article]):
    """'embeddings' (default) or 'keyword'."""
    if kind == "keyword":
        return KeywordRetriever(articles)
    return EmbeddingRetriever(articles)


def build_messages(question: str, hits: list[tuple[Article, float]]) -> list[dict]:
    """The chat messages for the model: the rules, then the articles and the question."""
    context = "\n\n".join(f"[{a.id}] {a.title}\n{a.text}" for a, _ in hits)
    user = f"Knowledge base articles:\n\n{context}\n\nQuestion: {question}"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def answer_question(question: str, retriever, llm, k: int = 3) -> dict:
    """Retrieve, augment, generate. Returns the answer, its sources, the model used and the time taken."""
    started = time.perf_counter()
    hits = retriever.search(question, k=k)
    answer = llm.chat(build_messages(question, hits))
    return {
        "answer": answer,
        "sources": [{"id": a.id, "title": a.title, "score": round(score, 3)} for a, score in hits],
        "provider": llm.name,
        "seconds": round(time.perf_counter() - started, 2),
    }
