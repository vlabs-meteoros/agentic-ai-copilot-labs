# Demo: Build and Serve a Local Ollama + FastAPI AI App

> [!IMPORTANT]
> A trainer demo for the Day 8 topic *Async and scalable RAG* (about 10 minutes). Participants can try it too if Ollama is installed on their VM.

**Ollama** runs open models (Qwen, Llama, Phi, Gemma ...) on your own machine and serves them with the **same API as OpenAI**, at `http://localhost:11434/v1`.
`app.py` puts a FastAPI web API in front of it, with the ordinary `openai` package: only `base_url` and the model name change.

## Run it

1. **Install Ollama** on Windows using the PowerShell installer (per-user installation), then download and test a small model:
   
   ```powershell
   irm https://ollama.com/install.ps1 | iex
   ollama pull qwen2.5:1.5b      # about 1 GB; on a slow CPU use qwen2.5:0.5b and set $env:OLLAMA_MODEL = "qwen2.5:0.5b"
   ollama run qwen2.5:1.5b "Say hello in Kannada"
   ```

2. From the labs repository root:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m uvicorn app:app --app-dir day8\demo-ollama-fastapi --port 8100
   ```

3. Open **http://127.0.0.1:8100/docs**: try `GET /models`, then `POST /chat` with `{"message": "Explain a message queue in two sentences."}`.
4. Streaming, in another terminal (the answer appears word by word):

   ```powershell
   curl.exe -N -X POST http://127.0.0.1:8100/chat/stream -H "Content-Type: application/json" -d '{\"message\": \"Write a haiku about Mysuru\"}'
   ```

## Talking points

* **Same API, different place.** Cloud (Azure OpenAI) and local (Ollama) differ only in `base_url` and model name. That's why KaveriAsk (Lab 22)
  can switch with `--provider ollama`.
* **`def`, not `async def`.** The endpoints call the synchronous `openai` client, so they're plain `def`: FastAPI runs them in a thread pool and one slow
  answer doesn't block the others. Lab 22, Task 3 shows what happens when you get this wrong.
* **Streaming** improves *perceived* speed: the first words come in a fraction of a second, although the whole answer takes as long.
* **Local vs cloud:** local = data stays on the machine, no per-token cost, works offline; but small models, slow on CPU, and you run the hardware.
  Open two browser tabs and send long prompts to both: a CPU serves one answer at a time, and the second waits. That's the case for a **queue** (Lab 22).
