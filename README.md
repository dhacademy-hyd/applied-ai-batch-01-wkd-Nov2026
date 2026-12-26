# Applied AI Engineering

## Batch 01 WKD November 2026

**Trainer:** Dawood Hussain · **DH Academy**

Classroom notebooks, local applications and AWS labs for Applied AI Engineering.
Each project includes its own setup instructions. Notebooks contain
their own helper functions and example data; no other notebook or app needs to run first.

## Sessions

| Session | Materials |
|---|---|
| 01 — Prompt Engineering and LLM Applications | [Open Session 01](session-01-prompt-engineering/README.md) |
| 02 — LLM Fundamentals and Local Inference | [Open Session 02](Session_02_materials_llm_fundamentals/README.md) |
| 03 — FastAPI for AI Applications | [Open Session 03](Session_03__FastAPI_for_AI_Applications/README.md) |
| 04 — FastMCP Application | [Open Session 04](Session_04_FastMcp_Application/README.md) |
| Enterprise Search — RAG and AWS | [Open the Copilot lab](Enterprise%20Search%20-%20RAG%20and%20AWS/README.md) |
| Agentic AI - Basics | [Open the Agentic AI module](Agentic%20AI%20-%20Basics/) |

Session 01 includes zero-shot and few-shot prompting, reusable prompt templates, Pydantic
validation, confidence review, prompt caching, document injection, a local invoice-processing
lab, chain-of-thought prompting and direct user-prompt injection. New sessions will be added
as separate folders in this repository.

Session 02 includes a SmolLM2 weights and embeddings demo and a Qwen3/Ollama local API demo.
Follow the [Session 02 README](Session_02_materials_llm_fundamentals/README.md) for its setup
guides and Git LFS instructions for downloading the bundled model checkpoint.

## Session 03 — FastAPI for AI Applications

The [Helpdesk Ticket Assistant](Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant/README.md) adds a typed FastAPI
backend and a React ticket studio called Deskflow. It demonstrates ticket classification,
policy-grounded reply drafts, Server-Sent Events (SSE), agent/viewer authorization, input
validation, rate limiting, provider error handling, and tests. Replies are drafts for human
review; the application does not send messages or update real helpdesk tickets.

Start in **mock mode** with synthetic tickets and no provider credentials. Live mode uses
an OpenRouter key for Jev classification and the configured reply model. The project also
includes a terminal demo and [learner notebook](Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant/learner_demo.ipynb).

After cloning, use Python 3.11+ (the course's Python 3.12 is suitable). From the repository
root, create an environment and build the frontend with Node.js and npm:

```powershell
Set-Location Session_03__FastAPI_for_AI_Applications\helpdesk-ticket-assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[dev,notebook]'
Set-Location frontend
npm ci
npm run build
Set-Location ..
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Save `.env` with `APP_MODE="mock"` and replace the `GATEWAY_API_KEY` placeholder with your
own local classroom key. Then start the backend from the same project folder:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [Deskflow](http://127.0.0.1:8000/ui/) or [Swagger](http://127.0.0.1:8000/docs).
Connect using your local gateway key. Follow the [project README](Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant/README.md)
for macOS setup, notebook steps, API examples, tests, and live configuration. The general
POC setup below describes Session 01; Session 03 uses the commands above, and Session 04
uses its own setup below.

Real `.env` files, installed dependencies, caches, and generated frontend builds are
excluded from GitHub. Notebook outputs are cleared; `.env.example` contains placeholders
only. Build the UI locally after cloning; Swagger and the Python demos work without it.

## Session 04 — FastMCP Application

The [Content Generation Workshop](Session_04_FastMcp_Application/README.md) builds a FastMCP
server with three tools: `generate_article`, `generate_newsletter`, and `generate_top10_qa`.
A FastAPI web application and an independent command-line client discover and call those
tools over MCP. Only the MCP server calls OpenRouter; the clients select tools explicitly
in Python code.

The project includes typed inputs and structured results, MCP tool discovery, a browser
form, Swagger endpoints, safe Markdown rendering, provider error handling, pinned
dependencies, and automated tests. See the [participant guide](Session_04_FastMcp_Application/docs/MCP_Participant_Guide.docx)
for MCP concepts, exercises, interview questions, and the application case study, and the
[verification record](Session_04_FastMcp_Application/VALIDATION.md) for the project's checks.

Use Python 3.11 to 3.14; this project was verified on Windows with Python 3.13.
From the repository root, set up a separate environment and configure your own OpenRouter
key and text/chat model:

```powershell
Set-Location Session_04_FastMcp_Application
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Save `.env` with your `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`, then start the MCP server
from the Session 04 folder in Terminal 1:

```powershell
.\.venv\Scripts\python.exe -m content_mcp.server
```

Open Terminal 2 in the same Session 04 folder and start the FastAPI client:

```powershell
.\.venv\Scripts\python.exe -m uvicorn web_app.main:app --reload --host 127.0.0.1 --port 8000
```

Open the [browser form](http://127.0.0.1:8000/), [Swagger UI](http://127.0.0.1:8000/docs),
or [tool discovery endpoint](http://127.0.0.1:8000/api/tools). FastAPI connects to the MCP
server at `http://127.0.0.1:8001/mcp`. Tool discovery works without a configured provider
key; generation requires your OpenRouter configuration and may incur model charges.
The newsletter is a topic digest rather than a search for current news.

Run the automated checks from the Session 04 folder:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m tests.http_smoke
```

Both checks use mocked provider responses and make no live OpenRouter calls. Follow the
[Session 04 README](Session_04_FastMcp_Application/README.md) for command-line client usage,
REST examples, configuration options, and troubleshooting. When following its original
trainer-machine path examples, use your cloned `Session_04_FastMcp_Application` folder.
Stop any earlier session's services before reusing ports 8000 and 8001.

## Enterprise Search — RAG and AWS

[Enterprise Search Copilot](Enterprise%20Search%20-%20RAG%20and%20AWS/README.md) pairs a React UI with FastAPI and LangChain. Follow a question from BM25 and vector retrieval to a cited answer. Compare re-ranking methods, inspect the retrieved passages and run RAGAS evaluation on a saved answer.

- [Start locally with OpenRouter](Enterprise%20Search%20-%20RAG%20and%20AWS/README.md#clean-windows-installation) using Python 3.11 and Node.js 22.12+. Copy the [backend template](Enterprise%20Search%20-%20RAG%20and%20AWS/backend/.env.example) to `backend/.env` and fill in `OPENROUTER_API_KEY`. Local search needs no AWS account.
- [Explore the Northwind notebook](Enterprise%20Search%20-%20RAG%20and%20AWS/notebooks/Northwind.ipynb) to trace the retrieval workflow.
- [Deploy the optional AWS lab](Enterprise%20Search%20-%20RAG%20and%20AWS/AWS%20Classroom%20Deployment.md) with EC2, RDS PostgreSQL and pgvector, Secrets Manager, CloudWatch and Bedrock Guardrails. AWS resources and live OpenRouter calls can incur charges. Follow the shutdown instructions after class.

Keep local credentials out of Git. Use Secrets Manager for the deployed app.

## Agentic AI - Basics

The [Agentic AI classroom module](Agentic%20AI%20-%20Basics/) traces the progression from a basic
LLM application to tool calling, conversation memory and ReAct, then explores state,
checkpoints, LangGraph, human approvals, error recovery, idempotency and multi-agent routing.

| Classroom material | What to explore |
|---|---|
| [Interactive notebook](Agentic%20AI%20-%20Basics/notebook/stage1_basic_llm_application_stage3_fixed.ipynb) | LLM calls, function calling, multi-turn chat, ReAct, state and persistence, LangGraph and agent architecture. |
| [Stage 5: Agent failure demo](Agentic%20AI%20-%20Basics/stage5_failure_demo/README.md) | Simulated crashes and persisted progress in a FastAPI + SQLite + React application. |
| [Stage 8: LangGraph human approval and recovery](Agentic%20AI%20-%20Basics/stage8_langgraph_hitl/README.md) | Interrupt and resume a workflow, inspect checkpoints and retry a failed node. |
| [Stage 9: Multi-agent systems](Agentic%20AI%20-%20Basics/stage9_multi_agent/README.md) | Supervisor routing, specialized order, returns, fraud review and refund agents, and shared state. |

Open the notebook or one demo folder in VS Code. Create an independent Python virtual
environment and install that folder's `requirements.txt`. Copy its `.env.example` to `.env`
and supply your own OpenRouter key if using live model calls. Never commit the real `.env`.
For the React demos, follow the linked guide to install frontend dependencies and start
FastAPI and Vite in separate terminals; run one demo at a time to avoid port conflicts.
Databases and checkpoints are generated locally and notebook outputs have been cleared.

## Set up a Windows laptop

### 1 Install Git for Windows

1. Download the installer from [Git for Windows](https://git-scm.com/install/windows).
2. Run it, retaining the recommended option that makes Git available from the command line.
3. Close and reopen PowerShell and VS Code after installation.
4. Check that Git is available:

```powershell
git --version
```

It should display a Git version. Cloning this public repository does not require an API key
or write access to the repository.

### 2 Install Python 3.12

Use Python 3.12 to match the course's verified environment. If `py -3.12 --version` already
works, continue to step 3.

Install the official [Python install manager](https://www.python.org/downloads/windows/),
reopen PowerShell, then run:

```powershell
py install 3.12
py -3.12 --version
```

The second command must show `Python 3.12.x`. If an older Python launcher owns `py`, use
`pymanager install 3.12` from the current install manager. If you already have Python 3.12
available as `python`, you can create environments using `python -m venv .venv` instead.

### 3 Install VS Code and Microsoft extensions

Install [Visual Studio Code](https://code.visualstudio.com/download). Open Extensions with
**Ctrl+Shift+X** and install the following extensions published by **Microsoft**:

| Extension | ID | Use |
|---|---|---|
| Python | `ms-python.python` | Python interpreter selection and editing |
| Jupyter | `ms-toolsai.jupyter` | Open and run `.ipynb` files |
| Pylance | `ms-python.vscode-pylance` | Recommended code completion and type information |

Reload VS Code if prompted. These extensions do not replace installing Python and the POC's packages.

### 4 Clone the course repository

Open PowerShell in a folder where you want to keep the course, then run:

```powershell
git clone https://github.com/dhacademy-hyd/applied-ai-batch-01-wkd-Nov2026.git
cd applied-ai-batch-01-wkd-Nov2026
```

This creates a local copy of the repository. You do not need to create your own GitHub
repository to run the examples. Alternatively, use GitHub's **Code > Download ZIP**, then
extract it before opening any files.

### 5 Open one POC and install its dependencies

For the first notebook, navigate to:

```powershell
cd session-01-prompt-engineering\01_zero_shot_prompting
```

In VS Code, use **File > Open Folder** and select this individual POC folder. Open a new
terminal there and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

These commands invoke the virtual environment directly. You do not need to activate it or
change PowerShell's execution policy. Repeat the environment/package setup for another POC
when you want to run that POC; its requirements are listed in its own folder.

### 6 Create your local OpenRouter configuration

Real `.env` files are intentionally excluded from GitHub. Copy the supplied blank-key template:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit and save `.env` in VS Code:

```dotenv
OPENROUTER_API_KEY=your_own_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-4.1-mini
OPENROUTER_RESPONSE_FORMAT=json_schema
```

Use your own [OpenRouter account](https://openrouter.ai/), API key and prepaid credits for live
model calls. The [detailed setup guide](session-01-prompt-engineering/VSCODE_SETUP.md#6-create-a-personal-openrouter-account-and-buy-api-credits)
explains account creation, credit purchases, API keys and spending limits.

Keep your real key only in the local ignored `.env`, not in notebook code or outputs. The
same personal key can be used in several POC `.env` files. No POC reads another POC's configuration.

### 7 Select the interpreter and notebook kernel

1. Press **Ctrl+Shift+P**, run **Python: Select Interpreter**, and choose the POC's
   `.venv\Scripts\python.exe`. Browse to it if it is not listed.
2. Open the `.ipynb` file.
3. Click **Select Kernel** in the upper-right corner, choose **Python Environments** if
   prompted, then select the same `.venv`.
4. Check that the correct Python is being used with a temporary notebook cell:

```python
import sys
from pathlib import Path
print(sys.executable)
print(Path.cwd())
```

The executable should point to your intended `.venv`. The working folder should normally
be the selected POC. If the notebook's printed `.env` path is wrong, update its `ENV_PATH`
to the actual local file path.

### 8 Run the notebook

- Begin with `LIVE = False` and execute cells from top to bottom using the Run button or
  **Shift+Enter**. Every notebook is independent.
- For real API calls, set `LIVE = True`, rerun the setup cell and then execute later cells.
- A kernel restart clears variables: rerun earlier cells before using their functions.
- JupyterLab and a manually started Jupyter server are not required for VS Code's notebook editor.
- Webpage downloading is separate from model calls. In POC 01, `PAGE_URL = ''` uses the
  embedded technical page without internet access; a populated URL downloads that page.
- Optional benchmark/attack loops have separate toggles and list their additional requests.

### 9 Run an application POC

Open an app's own folder, such as `05_confidence_human_review`. Create its `.venv`, install
its requirements and create its `.env` using the preceding steps. Then launch it with:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL printed by Streamlit, normally `http://127.0.0.1:8501`. Leave the terminal
running and press **Ctrl+C** to stop it. Start with **Offline demo** and a bundled fictional
invoice; select OpenRouter when ready for a live call.

## Get later session updates

From your local repository, check your changes and pull the newest published materials:

```powershell
git status
git pull --ff-only
```

If Git reports that local notebook edits conflict with incoming files, keep a separate practice
copy or commit your work on your own branch before updating. Do not discard your work to update.
Your ignored local `.env` files are not supplied or updated by this repository.

## Troubleshooting

| Symptom | Action |
|---|---|
| `git` is not recognized | Install Git for Windows, then reopen the terminal and VS Code. |
| Python runtime not found | Install Python 3.12 and verify `py -3.12 --version`. |
| `requirements.txt` not found | Open the individual POC folder and check the terminal location. |
| `ModuleNotFoundError` | Install requirements with that POC's environment and select the same notebook kernel. |
| No Python kernel | Install the notebook requirements, including `ipykernel`, and reselect the kernel. |
| PowerShell blocks activation | Use the explicit `.venv\Scripts\python.exe` commands; activation is unnecessary. |
| Notebook opens as JSON | Enable Microsoft's Jupyter extension and use **Reopen Editor With > Jupyter Notebook**. |
| OpenRouter 401 | Check the key and the `.env` file location. |
| OpenRouter 402 | Check the account balance and API key spending cap. |
| Unsupported JSON output format | Choose a compatible endpoint, or explicitly select `json_object` / `prompt_only` as supported by the POC. |
| Approval stays disabled | Enter a reviewer name and resolve the displayed checks. In the low-confidence sample, the correct total is 11800. |

See the [full Windows setup and OpenRouter guide](session-01-prompt-engineering/VSCODE_SETUP.md)
for more detail.

## Course notes

All invoice PDFs are fictional training examples. Offline responses are simulated and identified
as such. Model confidence is uncalibrated; human approval and independent validation remain
necessary. These are classroom POCs, not a payment system. Use only fictional or authorized
redacted documents for live model calls.

## Official setup references

- [Git for Windows](https://git-scm.com/install/windows)
- [Python on Windows](https://docs.python.org/3/using/windows.html)
- [VS Code notebooks](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)
- [VS Code kernel selection](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
- [OpenRouter quickstart](https://openrouter.ai/docs/quickstart)
