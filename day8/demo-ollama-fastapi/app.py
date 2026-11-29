"""Demo: a local language model (Ollama) behind a FastAPI web API.

    ollama pull qwen2.5:1.5b
    python -m uvicorn app:app --app-dir day8\\demo-ollama-fastapi --port 8100
    then open http://127.0.0.1:8100/docs

Ollama runs the model on this machine and speaks the same API as OpenAI (at http://localhost:11434/v1),
so the ordinary `openai` package works with it: only base_url and the model name change.
"""
import os
import time

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel, Field

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")

app = FastAPI(title="Local AI with Ollama", description=f"FastAPI in front of {MODEL} on Ollama")
client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")  # Ollama ignores the key, but the package needs one


class Prompt(BaseModel):
    message: str = Field(min_length=1, max_length=2000, examples=["Explain a message queue in two sentences."])
    system: str = "You are a helpful assistant for Kaveri Systems developers. Answer briefly."


def messages_for(p: Prompt) -> list[dict]:
    return [{"role": "system", "content": p.system}, {"role": "user", "content": p.message}]


@app.get("/models")
def models() -> dict:
    """The models Ollama has downloaded (ollama pull ...)."""
    return {"models": [m.id for m in client.models.list().data], "using": MODEL}


@app.post("/chat")
def chat(p: Prompt) -> dict:
    """The whole answer at once. A plain `def`: FastAPI runs it in a thread pool, so one slow answer doesn't block other requests."""
    started = time.perf_counter()
    r = client.chat.completions.create(model=MODEL, messages=messages_for(p), temperature=0.3)
    return {"reply": r.choices[0].message.content, "model": MODEL, "seconds": round(time.perf_counter() - started, 2),
            "tokens": r.usage.completion_tokens if r.usage else None}


@app.post("/chat/stream")
def chat_stream(p: Prompt) -> StreamingResponse:
    """The answer word by word, as the model writes it (try it with curl.exe -N, or Invoke-WebRequest)."""
    def tokens():
        for chunk in client.chat.completions.create(model=MODEL, messages=messages_for(p), temperature=0.3, stream=True):
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    return StreamingResponse(tokens(), media_type="text/plain; charset=utf-8")
