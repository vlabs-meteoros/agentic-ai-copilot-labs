# Agentic AI with Copilot: Hands-on Labs

Lab repository for the 10-session *Agentic AI with Copilot* program.
All labs run on the provided **Windows VM in VS Code**.

| **Module** | **Topic** | **Labs** |
|:---:|---|---|
| **1** | AI Fundamentals, Neural Networks, Pre-trained Models | [Day 1 labs](day1/README.md) (start with [Lab 0](day1/lab00-environment-setup/README.md)) |
| **2** | Tools and Ecosystems for LLM Agents, HF Transformers, GenAI Fundamentals | [Day 2 labs](day2/README.md) (start with **Before you start**) |
| **3** | GitHub Copilot, Prompting Fundamentals and Patterns, MCP | [Day 3 labs](day3/README.md) (start with **Before you start**) |
| **4** | Prompt Engineering for code, Developer Productivity (voice AI), Agent Mode | [Day 4 labs](day4/README.md) (start with **Before you start**) |
| **5** | Copilot Chat & Agent Mode on legacy code (context, multi-modal), refactoring, unit tests | [Day 5 labs](day5/README.md) (start with **Before you start**) |
| **6** | Debugging (TDD/BDD, static analysis, security), Code Understanding and Migration, Code Review | [Day 6 labs](day6/README.md) (start with **Before you start**) |
| **7** | GitHub Copilot with JavaScript (Spec Kit) and Python, GitHub Copilot Agents | [Day 7 labs](day7/README.md) (start with **Before you start**) |
| **8** | Async and scalable RAG (queues, workers, FastAPI), Checkpointing and memory layers (MongoDB, Mem0), End-user adoption | [Day 8 labs](day8/README.md) (start with **Before you start**) |
| **9** | ILT Setup, Agent Creation, Topic Management, Knowledge Integration | [README.md](copilot-studio-labs/Resources/Modules/README.md) (start with **Before you start**) |
| **10** | Capstone Projects | [README.md](capstone-project-statements/README.md) (start with **Before you start**) |
---

## Getting started

Start with **[Lab 0: Set Up Your Lab Environment](day1/lab00-environment-setup/README.md)**. It takes about 20 minutes and you only do it once per VM.

The short version, in a VS Code PowerShell terminal (<kbd>Ctrl</kbd>+<kbd>`</kbd>):

```powershell
cd $HOME\Desktop
git clone https://github.com/vlabs-meteoros/agentic-ai-copilot-labs.git
cd agentic-ai-copilot-labs
powershell -ExecutionPolicy Bypass -File .\setup\setup-windows.ps1 -Prefetch
```

Then **File > Open Folder... > Desktop\agentic-ai-copilot-labs**, open a notebook, and choose the **.venv** kernel.

### New day? Update first

At the start of each day, pull the new labs and re-run setup (it keeps your `.venv` and `.env` values):

```powershell
git pull
powershell -ExecutionPolicy Bypass -File .\setup\setup-windows.ps1 -Prefetch
```

### Using the terminal instead of notebooks

Day 1 Labs 2 and 3 also ship plain Python scripts. Activate the environment first:

```powershell
.\.venv\Scripts\Activate.ps1
python setup\verify_env.py
```

If activation is blocked, run `Set-ExecutionPolicy -Scope Process Bypass` in that terminal first.

---

## Repository layout

```
agentic-ai-copilot-labs/
├── README.md
├── requirements.txt
├── .env.example                  <-- copied to .env by setup (never commit .env)
│
├── setup/
│   ├── setup-windows.ps1
│   ├── verify_env.py
│   ├── prefetch_assets.py
│   └── requirements-tested.txt
│
├── copilot-studio-labs/
│   ├── Resources/
│   │   └── Modules/
│   │       ├── lab00-ILT-setup.md
│   │       └── lab01-create-agents.md
│   └── media/
│
├── capstone-project-statements/
│   ├── README.md
│   ├── 01-credit-limit-review.md
│   └── 02-legal-document-review.md
│
├── day1/
│   ├── lab00-environment-setup/
│   ├── lab01-azure-ai-services/
│   ├── lab02-transfer-learning/
│   └── lab03-datasets-tokenizers/
│
├── day2/
│   ├── data/                       <-- Kaveri Systems helpdesk knowledge base (Labs 5-6, 9)
│   ├── lab04-hf-hub-cli/
│   ├── lab05-llm-usage/
│   └── lab06-prompt-variations/
│
├── day3/
│   ├── lab07-copilot-in-vscode/
│   ├── lab08-prompting-patterns/
│   └── lab09-mcp-server/
│
├── day4/
│   ├── start-kaveridesk.ps1        <-- copies KaveriDesk to Desktop\kaveridesk (Labs 10, 12)
│   ├── kaveridesk/                 <-- KaveriDesk helpdesk app (starting point, don't edit here)
│   ├── lab10-analyze-document-code/
│   ├── lab11-voice-agent/
│   └── lab12-agent-mode/
├── day5/
│   ├── start-kavericlaims.ps1  <- copies the KaveriClaims app to Desktop\kavericlaims (Labs 13 and 14)
│   ├── kavericlaims/           <- the KaveriClaims expense-claims app (starting point, don't edit here)
│   ├── lab13-context-multimodal/
│   └── lab14-unit-tests/
│
├── day6/
│   ├── start-kavericlaims-day6.ps1  <- copies KaveriClaims 2.0 to Desktop\kavericlaims-day6 (Labs 16-18)
│   ├── kavericlaims/                <- KaveriClaims 2.0 (starting point, don't edit here)
│   ├── lab16-consolidate-refactor/
│   ├── lab17-debug-tdd-sca/
│   └── lab18-issues-security-review/
├── day7/
│   ├── start-kaverirooms.ps1   <- copies the KaveriRooms app (JavaScript) to Desktop\kaverirooms (Lab 19)
│   ├── start-kaveriassets.ps1  <- copies the KaveriAssets app (Python) to Desktop\kaveriassets (Labs 20-21)
│   ├── kaverirooms/            <- meeting-room booking: Node.js, no packages (starting point, don't edit here)
│   ├── kaveriassets/           <- the IT asset register (starting point, don't edit here)
│   ├── lab19-spec-kit/
│   ├── lab20-add-features/
│   └── lab21-ai-agent/
└── day8/
    ├── start-garnet.ps1
    ├── start-kaveriask.ps1
    ├── start-kavericode.ps1
    ├── kaveriask/              <- Helpdesk RAG with a queue and workers (Lab 22 starting point; don't edit here)
    ├── kavericode/             <- Terminal coding assistant with memory (Lab 23 starting point; don't edit here)
    ├── kaveri-leave/           <- Small project KaveriCode works on (Lab 23 starting point; don't edit here)
    ├── demo-ollama-fastapi/    <- Trainer demo: local model behind FastAPI
    ├── lab22-queue-rag/
    └── lab23-memory-assistant/
```
