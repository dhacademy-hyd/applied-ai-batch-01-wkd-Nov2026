# IT Helpdesk Ticket Triage and Reply Assistant

[Session 03 overview](../README.md) · [Course overview](../../README.md)

**Week 3 teaching POC — FastAPI, Jev classification, and reply drafts through OpenRouter.**
Python 3.11+; verified on Windows with Python 3.13. Mock mode uses no provider keys or
network calls after installation. Live mode uses one OpenRouter key for both models.
Replies are drafts only; the application never sends messages or updates real tickets.

**All settings go in `.env`. There are no interactive credential prompts.** The server,
terminal demo, and notebook read the file. An environment variable with the same name
takes precedence. Save the file and restart Uvicorn after changing server settings.

## React UI — quickest way to demonstrate the project

The React frontend is **Deskflow**, a local ticket studio with triage, reply drafting,
SSE streaming, and an inspector showing actual HTTP requests/responses and named events.
Build the UI once after cloning using Node.js and npm (see Step 1 below). Generated
`frontend/dist/` files are excluded from GitHub. FastAPI serves your local build, so
no separate Node.js server is needed after building.

1. Complete Steps 1 and 2 below, including the frontend build and local `.env` setup.
   Start FastAPI using Step 3. If it is already running, restart it after the first UI build.
2. Open **http://127.0.0.1:8000/ui/** in a browser.
3. In **Classroom access key**, enter the value of `GATEWAY_API_KEY` from `.env` and click
   **Connect securely**. This visible UI sign-in is part of the authentication lesson;
   the file-based server setup still has no hidden prompts.
4. Click **Triage ticket**, then **Generate draft** or **Stream reply**. Expand **Under the
   hood** to inspect actual requests, JSON responses, and `delta` / `done` / `error` events.
5. Use **Test 401 · no key** and **Test 422 · invalid input**. They deliberately make rejected
   requests without calling AI. The **How it works** page explains each boundary.

The browser keeps the classroom key in React memory only; it does not save it in local
storage, cookies, URLs, or request history. Refreshing or disconnecting clears the key.
The request inspector redacts Authorization headers. OpenRouter credentials remain in
FastAPI's `.env` and are never delivered to the frontend.

### Optional: demonstrate authorization with a viewer

Your existing `GATEWAY_API_KEY` grants the **agent** role and ticket permissions. To add a
second, read-only classroom role, put this separate value in your backend `.env` and restart
Uvicorn (choose your own value if preferred):

```dotenv
VIEWER_API_KEY="classroom-viewer-key"
```

Disconnect in the UI, then connect using the viewer key. Authentication succeeds, but
triage/draft buttons are disabled. Click **Test restricted POST** to send a real request:
FastAPI returns **403** before a provider is called. Changing frontend JavaScript or calling
the API directly cannot bypass the server's role check.

| Role | GET /auth/session | Ticket POST endpoints |
| --- | --- | --- |
| Agent (`GATEWAY_API_KEY`) | 200; permissions `triage`, `draft` | Allowed |
| Viewer (`VIEWER_API_KEY`, optional) | 200; no ticket permissions | 403 |
| Missing/incorrect key | 401 | 401 |

Authentication verifies the key; authorization checks the role. These are shared classroom
keys, not user accounts or OAuth/JWT login. `/health`, `/docs`, `/openapi.json`, and the UI
shell remain public. The viewer can inspect its own role but cannot retrieve tickets or drafts.
 The service does not persist tickets.

## Windows PowerShell — complete setup first

Clone the [course repository](https://github.com/dhacademy-hyd/applied-ai-batch-01-wkd-Nov2026)
first. In the commands below, replace `<repository-path>` with the absolute path to your
local `applied-ai-batch-01-wkd-Nov2026` folder. Each new terminal starts in this project folder.
Python 3.11+ is required; the course Python 3.12 environment is suitable. Install Node.js
and npm to build the React UI; `frontend/package.json` specifies the supported Node version.

### 1. Project folder and dependencies [first setup only; no provider credentials]

```powershell
Set-Location -LiteralPath '<repository-path>\Session_03__FastAPI_for_AI_Applications\helpdesk-ticket-assistant'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[dev,notebook]'
Set-Location frontend
npm ci
npm run build
Set-Location ..
```

Create your own environment after cloning. No activation or PowerShell execution-policy
change is needed. Python and npm dependency installation need internet; mock runtime and
automated tests do not. `pyproject.toml` defines Python dependencies,
`requirements-verified.txt` records the original verified Windows versions, and
`frontend/package-lock.json` locks frontend dependencies. Keep the generated `frontend/dist/`
locally. The backend, Swagger, terminal demo, and notebook also work without the React build.

### 2. Edit `.env` [no provider credentials for mock mode]

Run these commands from the project directory. They preserve an existing `.env`:

```powershell
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
notepad .env
```

In the editor, set the following fields, **save**, and close the editor:

```dotenv
APP_MODE="mock"
GATEWAY_API_KEY="<your-own-local-gateway-key>"
```

The gateway key is a local password you choose yourself. The value above is an example
for the localhost classroom demo. If you already chose a key, keep your existing value.
Leave the other settings in the file. Mock mode does not use the OpenRouter key.
The `.env.example` gateway value is deliberately a placeholder and must be replaced.
Do not commit or share your real `.env`.

### 3. Start FastAPI in terminal 1 [no provider credentials in mock mode]

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave terminal 1 running. In a **second PowerShell terminal**, run:

```powershell
Set-Location -LiteralPath '<repository-path>\Session_03__FastAPI_for_AI_Applications\helpdesk-ticket-assistant'
Invoke-RestMethod 'http://127.0.0.1:8000/health'
Start-Process 'http://127.0.0.1:8000/ui/'
Start-Process 'http://127.0.0.1:8000/docs'
```

Health should show `status: ok` and `mode: mock`. This is the reliable way to confirm the
active mode. Swagger's **Authorize** button accepts your `.env` gateway key alone; it adds
`Bearer` for you. You can demonstrate the API through Swagger or continue below.

### 4. Call triage, then reuse the result in terminal 2 [no provider credentials in mock mode]

```powershell
.\.venv\Scripts\python.exe scripts/demo_requests.py
```

This script reads the gateway key from `.env`, submits the shared synthetic ticket to
`/tickets/triage`, reuses that response for `/tickets/reply`, and prints both results.
It asks for no keys. When the normal `PS ...>` prompt returns, reuse **this same terminal**
for Step 5. Leave terminal 1 running FastAPI.

### 5. Run the learner notebook in terminal 2 [no provider credentials in mock mode]

```powershell
.\.venv\Scripts\python.exe -m ipykernel install --prefix .venv --name helpdesk-week3 --display-name 'Helpdesk Week 3 (.venv)'
.\.venv\Scripts\python.exe -m jupyterlab learner_demo.ipynb
```

Choose **Helpdesk Week 3 (.venv)** as the kernel. Run all cells from top to bottom.
The first cell reads the gateway key from the project's `.env` automatically. There is
no popup asking for it. If it is missing or still a placeholder, edit `.env` and rerun the
cell. Launch Jupyter from the project directory so the notebook can find `.env`.

The notebook demonstrates triage, a complete draft, incremental SSE, an intentional 401,
and validation. Keep both server terminals running. Clear notebook outputs before sharing.

### 6. Optional: verify the implementation or your code changes [no provider credentials]

Skip this step if you only want to try the demo. Run it to check your installation or
changes made for the assignment. The tests cover additional failures and boundary cases
beyond the notebook's demonstration.

Open a **third PowerShell terminal**. Leave FastAPI in terminal 1 and JupyterLab in terminal 2
running. In terminal 3:

```powershell
Set-Location -LiteralPath '<repository-path>\Session_03__FastAPI_for_AI_Applications\helpdesk-ticket-assistant'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe scripts/smoke_test.py
```

Run each command after the previous one finishes. The smoke test uses its own temporary
mock server on a different available loopback port and generated test credentials. It
checks the terminal demo, all endpoint paths, Swagger/OpenAPI, and all notebook code cells.
It does not use your real provider keys, alter `.env`, or stop your existing servers.
You can close terminal 3 after these commands finish.

### 7. Switch to live mode by editing `.env` [OPENROUTER CREDENTIAL REQUIRED]

Stop Uvicorn in **terminal 1** with **Ctrl+C**. Open the existing file:

```powershell
notepad .env
```

Keep your current `GATEWAY_API_KEY`. Set these four fields, then save the file:

```dotenv
APP_MODE="live"
JEV_MODEL="~typesafe/jev-latest"
OPENROUTER_API_KEY="replace-with-your-actual-openrouter-key"
OPENROUTER_MODEL="openai/gpt-4.1-mini"
```

Put your real OpenRouter key in that local file, replacing the placeholder. That one key
is used for both Jev decisions and reply text. The gateway key must be different.
No TypeSafe key is used; delete any old `JEV_API_KEY` line if present.
`openai/gpt-4.1-mini` is the suggested reply model; you can choose another available text
model. Jev produces decisions and cannot be used as the reply-writing model.
Live requests may use paid credits.

Start FastAPI again in terminal 1:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Check `/health` in Swagger or open `http://127.0.0.1:8000/health` in the browser: it should
report `mode: live`. Rerun the notebook from its first cell; it rereads `.env`. If you changed
the gateway key, also update Swagger Authorize. There is no need to restart JupyterLab.
To return to mock, stop Uvicorn, set `APP_MODE="mock"` in `.env`, save, and restart it.

### When you finish

Press **Ctrl+C** in the FastAPI and JupyterLab terminals; confirm Jupyter's shutdown if
asked. The `.env` file remains ready for next time. For a later session, start FastAPI and
JupyterLab again; you do not need to reinstall dependencies or reenter credentials.

## macOS Terminal — self-contained setup

Clone the course repository first. The commands below assume the clone is at
`~/applied-ai-batch-01-wkd-Nov2026`; substitute its actual location. Install Node.js and
npm for the one-time frontend build before starting FastAPI.
Python 3.11+ must be installed. The Windows dependency snapshot is for reference; use
`pyproject.toml` on macOS.

### 1. Install and edit `.env` [no provider credentials for mock mode]

```bash
cd "$HOME/applied-ai-batch-01-wkd-Nov2026/Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant"
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev,notebook]'
(cd frontend && npm ci && npm run build)
if [ ! -f .env ]; then cp .env.example .env; fi
nano .env
```

Set `APP_MODE="mock"` and replace the gateway placeholder with your own local classroom
key. Save with **Ctrl+O**, press Enter, and exit with **Ctrl+X**. Keep an existing gateway
key if you already chose one. No key prompts are used. Installation needs internet.

### 2. Start FastAPI in terminal 1 [no provider credentials in mock mode]

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave it running. Open a second Terminal window:

```bash
cd "$HOME/applied-ai-batch-01-wkd-Nov2026/Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant"
curl --fail --silent http://127.0.0.1:8000/health
open http://127.0.0.1:8000/ui/
open http://127.0.0.1:8000/docs
.venv/bin/python scripts/demo_requests.py
```

Health should say `mock`. The terminal demo reads `.env` and prints triage and reply
results. Swagger Authorize uses the same gateway key, entered without `Bearer`.

### 3. Start JupyterLab in terminal 2 [no provider credentials in mock mode]

After the demo returns to the prompt, run:

```bash
.venv/bin/python -m ipykernel install --prefix .venv --name helpdesk-week3 --display-name 'Helpdesk Week 3 (.venv)'
.venv/bin/python -m jupyterlab learner_demo.ipynb
```

Select **Helpdesk Week 3 (.venv)** and run all cells. The notebook automatically reads the
gateway key from `.env`, without a popup. Keep both servers running. Clear outputs before
sharing the notebook.

### 4. Optional verification [no provider credentials]

Open a third Terminal window and leave the first two running:

```bash
cd "$HOME/applied-ai-batch-01-wkd-Nov2026/Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant"
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python scripts/smoke_test.py
```

Each command finishes and returns to the prompt. The smoke server uses a separate
available port, and no real provider credentials are used. Close terminal 3 afterwards.

### 5. Live mode [OPENROUTER CREDENTIAL REQUIRED]

Stop Uvicorn in terminal 1 with **Ctrl+C**, then edit `.env`:

```bash
nano .env
```

Keep your gateway key and set:

```dotenv
APP_MODE="live"
JEV_MODEL="~typesafe/jev-latest"
OPENROUTER_API_KEY="replace-with-your-actual-openrouter-key"
OPENROUTER_MODEL="openai/gpt-4.1-mini"
```

Replace the OpenRouter key placeholder with your real provider key and save. No separate
TypeSafe key is used. Restart FastAPI in terminal 1:

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify `/health` reports `live` and rerun the notebook from its first cell. Live requests
may use credits. Return to mock by stopping Uvicorn, changing `APP_MODE` to `mock`, saving,
and restarting. Stop both FastAPI and JupyterLab with Ctrl+C when finished.

## Settings are read from a file

The server reads `.env` at startup. The terminal demo reads the project's `.env` each run.
The notebook reads `.env` when you rerun its first cell. Environment variables override
file values. There are no setup or notebook credential prompts.

If you want an optional configuration check before starting the server, run
`python scripts/configure.py` with your `.venv` interpreter. It validates the existing
file, prints only the active mode, makes no provider requests, and does not change `.env`.
The older `--mode live` argument now checks that `.env` already selects live; it never
changes modes or asks questions. Edit the file to change modes.


## API contract and the one shared ticket

> I reset my password, but I still can’t sign in. My shift starts in 10 minutes.

This is a synthetic account-lockout scenario: the draft requests identity verification and
lockout checks; it never claims the account is actually locked or already unlocked.

| Method and path | Authentication | Behavior |
| --- | --- | --- |
| `GET /health` | None | Liveness and active mode; never calls a provider |
| `GET /auth/session` | Agent or viewer bearer key | Role and permissions; never calls a provider |
| `POST /tickets/triage` | Gateway bearer key | Jev (or deterministic mock) category/priority; Python review rule |
| `POST /tickets/reply` | Gateway bearer key | Server policy lookup and complete draft from OpenRouter (or mock) |
| `POST /tickets/reply/stream` | Gateway bearer key | Same request; named SSE events from actual provider chunks in live mode |

Ticket POST requests require agent permission and use `Content-Type: application/json` and
`Authorization: Bearer <your-classroom-gateway-key>`. The gateway key is never a provider key.
`text` must be a string; outer whitespace is trimmed. The resulting text must contain
**1–4000 Unicode characters**. Unknown fields are rejected. Categories are `login`,
`software_install`, `other`; priorities are `low`, `normal`, `high`.

Triage request:

```json
{"text":"I reset my password, but I still can’t sign in. My shift starts in 10 minutes."}
```

Mock triage response, HTTP `200`:

```json
{"category":"login","priority":"high","review_required":true}
```

Reply and streaming request (reuse the full triage result):

```json
{
  "text": "I reset my password, but I still can’t sign in. My shift starts in 10 minutes.",
  "triage": {"category":"login","priority":"high","review_required":true}
}
```

Mock reply response, HTTP `200`:

```json
{
  "draft": "I understand you still cannot sign in after resetting your password, and your shift is starting soon. Please stop repeated sign-in attempts and confirm you are using the company sign-in page and correct username. Contact the IT service desk through the approved internal channel for identity verification and account-lockout checks. Do not share your password, MFA code, or recovery code. A human must review this draft before use.",
  "policy_id": "LOGIN-001",
  "review_required": true,
  "draft_only": true
}
```

`review_required` is **always recomputed as `priority == high`**, including reply and stream.
A client-supplied false flag cannot suppress high-priority review. This stateless teaching
API trusts the client's enum category/priority; a client could change them between calls.
It does not authenticate the provenance of a classification. Later production work would
bind the classification to the ticket in trusted storage or a signed result. Policy text
and identifiers are resolved from `app/policies.json`; the client cannot supply them.

The system prompt holds approved policy and server-computed triage; a separate user
message contains JSON-encoded customer input. This helps separate instructions from data,
but model compliance is not guaranteed. Review all drafts, including normal/low priority.
The high flag requires an additional human handoff in the classroom workflow; this POC
performs no real handoff and does not send anything.

## SSE contract and failure behavior

Use a streaming POST client such as `httpx.stream` in the notebook; browser `EventSource`
cannot issue this authenticated POST. Response media type is `text/event-stream`.
Every event has a name and a single JSON `data` payload. Chunk boundaries may differ.

```text
event: delta
data: {"text":"I understand you still cannot sign in after reset"}

... additional delta events ...

event: done
data: {"policy_id":"LOGIN-001","review_required":true,"draft_only":true}

```

Concatenate `delta.text` values to obtain the draft. `done` is the only success signal.
It contains policy/review metadata, not a repeated full draft. A post-start failure looks like:

```text
event: error
data: {"code":"provider_failure","message":"The AI provider failed or returned an invalid response. Try again later."}

```

A timeout uses `code: provider_timeout` and message
`The AI provider timed out. Try again later.` Treat the partial draft as incomplete and
unsuitable for use. An error closes the stream and never emits `done`. EOF without either
terminal event is also incomplete. App SSE is distinct from OpenRouter's upstream format:
the adapter reads upstream `data` frames, ignores comments and non-content chunks, checks
embedded errors, and requires a normal stop and `[DONE]`. Truncation and token-limit endings
are errors. Live mode forwards actual generated text chunks; it never splits a full reply
into simulated provider chunks. Mock mode deliberately splits its deterministic text.

Auth, the classroom rate limit, and body validation finish before provider calls. The first
nonempty upstream text chunk is prefetched **before response headers**. An HTTP/transport
failure, invalid response, empty stream, or timeout known at that point returns HTTP
`502`/`504` JSON. Once the first chunk is ready, subsequent failures use `error` events under
HTTP `200`. Disconnecting the client cancels iteration and closes the upstream HTTP stream.
A per-call/per-stream-read deadline limits provider waits; it is not a total stream-duration
budget. Connection setup and inter-chunk waits are bounded. There is no automatic retry.

## Errors, security, and rate limits

| Status | Trigger | Public behavior |
| --- | --- | --- |
| `401` | Missing, incorrect, or non-bearer gateway credential | `{"detail":"Missing or invalid bearer API key."}` and `WWW-Authenticate: Bearer` |
| `403` | Valid viewer key attempts a ticket POST | `{"detail":"Your viewer role cannot triage tickets or generate drafts."}`; no provider call |
| `422` | Blank/overlong/non-string text, unknown enums/fields, missing triage | `detail` list with `loc`, `type`, and generic `msg`; input values omitted |
| `429` | Authenticated key exceeds classroom window | `{"detail":"Classroom rate limit exceeded. Try again later."}` and integer `Retry-After` seconds |
| `502` | Provider HTTP failures, rejected credentials, upstream quota, invalid JSON/schema, incomplete draft | `{"detail":"The AI provider failed or returned an invalid response. Try again later."}` |
| `504` | Local provider deadline, HTTP transport timeout, or upstream HTTP 408/504 | `{"detail":"The AI provider timed out. Try again later."}` |

An upstream `429` is an AI provider failure (`502`) here; local `429` always means this
classroom limiter. Embedded streaming provider errors use `provider_failure`; transport/read
timeouts use `provider_timeout`. After headers are sent, HTTP status cannot change.

Intentional `401`: execute a triage request in Swagger before Authorize (or use the notebook
cell). Intentional `422`: authorize and send `{"text":"   "}`. To observe a local `429`,
set `RATE_LIMIT_REQUESTS=1` in `.env`, restart, and make two valid POST requests within
60 seconds. Restore it to `30` afterwards. Tests reproduce provider `502`/`504` and SSE error
paths using injected providers without spending credits.

`RATE_LIMIT_REQUESTS=30` per `RATE_LIMIT_WINDOW_SECONDS=60` by default. All three ticket endpoints and
`GET /auth/session` share a sliding window for each authenticated key. Validly authenticated invalid
bodies also consume quota. Missing/invalid keys do not. Each stream counts as one request.
This in-memory limiter applies **within one server process only** and resets on restart.
Use one worker for the lab; multiple workers would each have separate limits. The agent and optional viewer keys have independent windows.
Classroom participants sharing a key also share its quota.
`/health`, `/docs`, and `/openapi.json` are public and do not consume quota.

The application logs mode, not ticket text, credentials, upstream bodies, or raw exceptions.
Validation responses omit input echoes. Standard Uvicorn access logs contain endpoint paths,
not bodies; keep credentials in headers and never in URLs. Do not enable HTTP wire/debug
logging with secrets. The React frontend is included; no ticket persistence, database, LangChain, LangGraph,
or FastMCP is included. Everything is local to `127.0.0.1`; no public tunnel is used or started.
Demonstrate SSE locally over Google Meet screen share.

## Configuration reference

Environment variables override `.env`; settings load when the ASGI lifespan starts. Run
Uvicorn from the project directory so it finds `.env`. Restart after configuration changes.

| Variable | Default | Meaning |
| --- | --- | --- |
| `APP_MODE` | `mock` | Exactly `mock` or `live`; no implicit live fallback |
| `GATEWAY_API_KEY` | None | Required in both modes; agent role; independent of AI credentials |
| `VIEWER_API_KEY` | Empty | Optional distinct read-only viewer key for the 403 authorization demonstration |
| `JEV_MODEL` | `~typesafe/jev-latest` | Jev decision model accessed through OpenRouter |
| `OPENROUTER_API_KEY` | Empty | **Live: one key required for both Jev and reply generation** |
| `OPENROUTER_MODEL` | Empty | **Live: required** text model; example file suggests `openai/gpt-4.1-mini` |
| `PROVIDER_TIMEOUT_SECONDS` | `30` | Positive, at most 300; per operation/stream-read timeout |
| `RATE_LIMIT_REQUESTS` | `30` | Positive integer, shared ticket request window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Positive integer, window length |

Never commit `.env` or notebook outputs containing credentials. No real keys are included.

## Architecture

```mermaid
flowchart LR
    C[React UI, Swagger, or learner notebook] -->|Bearer key and JSON / SSE| A[FastAPI routes]
    A --> D[Depends: authentication, rate limit, permissions]
    A --> V[Pydantic schemas and enums]
    A --> W[Helpdesk workflow and deterministic review rule]
    W --> J[Async Jev classifier adapter]
    J --> JP[Jev through OpenRouter System One API]
    W --> P[Local approved policies.json]
    W --> O[Async OpenRouter reply adapter]
    O --> OP[OpenRouter chat completions]
    M[Deterministic mock providers] -. mock mode .-> W
```

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI / Depends
    participant W as Workflow
    participant J as Jev via OpenRouter
    participant P as Local policies
    participant O as OpenRouter
    C->>A: POST /tickets/triage + bearer + text
    A->>A: Authenticate, rate-limit, authorize, validate
    A->>W: Triage typed request
    W->>J: State + category/priority Choice questions
    J-->>W: Typed choices
    W->>W: review_required = priority is high
    W-->>A: Triage result
    A-->>C: 200 category, priority, review_required
    C->>A: POST /tickets/reply + text + triage
    A->>A: Authenticate, rate-limit, authorize, validate
    A->>W: Draft request
    W->>W: Recompute review flag
    W->>P: Resolve category policy
    P-->>W: Approved policy + ID
    W->>O: System policy/triage + customer input
    O-->>W: Complete draft
    W-->>A: Draft + policy ID + review flag
    A-->>C: 200 draft_only response
```

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI / workflow
    participant O as OpenRouter
    C->>A: POST /tickets/reply/stream
    A->>A: Auth, limit, permission, validation, review rule, policy lookup
    A->>O: stream=true
    A->>O: Prefetch first text chunk
    alt Failure before headers
        O-->>A: Failure / timeout
        A-->>C: HTTP 502 / 504 JSON
    else First chunk ready
        O-->>A: First text delta
        A-->>C: HTTP 200 + SSE delta JSON
        loop More chunks
            O-->>A: Text delta
            A-->>C: SSE delta JSON
        end
        alt Normal stop and DONE
            O-->>A: Completion
            A-->>C: SSE done JSON with policy metadata
        else Provider failure after start
            O-->>A: Error / timeout / truncated stream
            A-->>C: Sanitized SSE error JSON; close, no done
        end
    end
    opt Client disconnect
        C--xA: Disconnect
        A->>O: Cancel and close upstream stream
    end
```

## Code map and tests

```text
helpdesk-ticket-assistant/
  app/
    main.py             ASGI entry point, short routes and exception handlers
    streaming.py        SSE framing, preflight, and guaranteed disconnect cleanup
    schemas.py          Typed requests/responses, session permissions and enums
    dependencies.py     Depends auth, limiter, provider injection
    config.py           Environment settings and startup credential checks
    workflows.py        Review rule, policy context, reply orchestration (Week 4 seam)
    providers.py        Async HTTP adapters, protocols, deterministic mocks, SSE parser
    policies.json       Local approved teaching policies
    errors.py           Sanitized error types
  scripts/
    configure.py        Optional prompt-free validation of the existing .env
    demo_requests.py    Prompt-free terminal triage/reply demo
    smoke_test.py       Temporary loopback Uvicorn and notebook verification
  tests/
    test_api.py         Endpoint, auth, validation, rate limit, errors, SSE/disconnect
    test_providers.py   Official wire shapes via httpx.MockTransport; no live requests
  frontend/
    src/App.jsx         React ticket studio and learning views
    src/lib/api.js      Fetch calls, HTTP errors and SSE parser
    src/lib/api.test.js  Offline frontend API/stream tests
    dist/               Generated locally by npm run build; ignored by Git
    package.json        React/Vite dependencies and scripts
    package-lock.json   Exact npm dependency lock
  learner_demo.ipynb     Cleared outputs; automatic .env key; account-lockout example
  sample_tickets.json    Synthetic examples and expected mock results
  .env.example           Placeholders only
  .gitignore
  pyproject.toml
  requirements-verified.txt
  README.md
```

Tests use FastAPI dependency overrides and mocked HTTP transports. They verify success,
the review rule for all priorities, invalid inputs, missing/invalid keys, cross-route quota,
window reset, provider errors/timeouts, malformed responses, SSE completion/errors,
truncated streams, and disconnect cleanup. Rejected requests assert zero provider calls.
Run the backend and frontend checks above to verify your local setup. The smoke test
uses mock providers and temporary credentials; it makes no paid provider calls.


## React development and classroom walkthrough

### Building and running the UI after cloning

From `frontend/`, run `npm ci` and `npm run build` once. Then start FastAPI and open
`/ui/`. The frontend and backend share `127.0.0.1:8000`. Rebuild after frontend changes.
React uses fetch with relative `/auth`, `/tickets`, and `/health` paths. FastAPI's StaticFiles
serves the compiled React assets. No additional terminal or Node.js process is needed.
The original Swagger, terminal demo, and learner notebook continue to work.

### Editing React [optional development workflow]

Node.js and npm are needed for the initial frontend build and later frontend development.
The manifest declares Node.js 18+; the original verification used Node 18 with Vite 6.4.6.
The npm lock records exact dependency versions.

In a new PowerShell terminal (keep FastAPI running on port 8000):

```powershell
Set-Location -LiteralPath '<repository-path>\Session_03__FastAPI_for_AI_Applications\helpdesk-ticket-assistant\frontend'
npm ci
npm run dev
```

Open **http://127.0.0.1:5173/ui/**. The Vite proxy forwards API requests to FastAPI on
port 8000. In this development arrangement, React and FastAPI are separate processes,
but the browser makes same-origin calls to Vite. A wildcard CORS policy is not required;
CORS does not replace authentication or authorization. Stop Vite with Ctrl+C when done.

To test and rebuild (in the frontend directory, after stopping Vite or in a free terminal):

```powershell
npm test
npm run build
```

Refresh `/ui/` on the FastAPI server after rebuilding. If the server started before the
first build existed, restart Uvicorn once so the static mount is added. Keep provider
keys in the backend `.env`; do not create `VITE_OPENROUTER_API_KEY` or embed credentials
in frontend source. The existing Node modules can be reused; rerun `npm ci` only when needed.

On macOS, the equivalent optional development commands are:

```bash
cd "$HOME/applied-ai-batch-01-wkd-Nov2026/Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant/frontend"
npm ci
npm run dev
```

After stopping Vite, run `npm test` and `npm run build` from that same directory.

### Five-minute UI demo

1. Open the UI before connecting: health is public; ticket buttons are locked.
2. Try an incorrect classroom key: the session request returns **401**, with no AI call.
3. Connect with the agent key: show **GET /auth/session**, its role/permissions, and the
   redacted bearer header in **Under the hood**. This is authentication.
4. Triage the shared account-lockout ticket: inspect the POST body and typed response.
   Generate a draft and show how the triage JSON is reused in the next POST.
5. Stream a reply: watch the text and the actual SSE timeline. `done` confirms success.
   Stop a new stream midway: the partial draft is marked incomplete and cannot be copied.
   Mock chunks are deliberately paced for teaching; live chunks are actual provider text.
6. Click **Test 422** and **Test 401**. Explain that rejected requests do not call providers.
7. If a viewer key is configured, disconnect and reconnect as a viewer. The session succeeds,
   but **Test restricted POST** receives **403**. This is server-side authorization.
8. Open **How it works**, then use browser DevTools Network alongside the built-in inspector
   to demonstrate request headers, JSON, response status, and streaming behavior.

There is no user account database, session cookie, or token refresh flow. A browser refresh
ends this in-memory classroom session. High-priority review remains a business rule, while
agent/viewer permissions control API access. Drafts are never sent or submitted elsewhere.


## Instructor walkthrough (about 45 minutes)

1. **5 min — contract:** show `/health`, `/docs`, enums, and the 4000-character limit.
   Read the one synthetic account-lockout ticket. Ask learners what belongs in Python rules.
2. **7 min — security:** start in mock mode. Show the intentional `401`, authorize, triage
   the ticket, and identify `login/high/true`. Show that high priority drives human review.
3. **8 min — draft:** reuse that triage JSON. Open `policies.json` and follow the server
   lookup into the system prompt. Explain why the client cannot provide policy text.
4. **8 min — stream:** run the notebook SSE cell locally. Compare delta events to a complete
   reply and identify `done` as the success marker. Use the automated tests to show early
   HTTP failures, later SSE error events, and socket cleanup on disconnect.
5. **5 min — limits:** demonstrate `422`; temporarily set a one-request rate limit and show
   `429` with `Retry-After`. Restore defaults and run the offline test suite.
6. **7 min — live [PROVIDER CREDENTIALS REQUIRED]:** stop, edit .env for live, restart, verify
   `/health`, and repeat the identical notebook calls. Show which adapter each endpoint uses.
   If credentials are unavailable, remain in mock and explicitly label live as untested.
7. **5 min — refactor seam:** trace `Depends(get_workflow)` into the reply workflow. Keep the
   public API stable when replacing generation orchestration in Week 4.

Never show `.env`, enter keys into a projected text editor, or use real customer tickets.
SSE is shown locally over Google Meet screen share; this lab does not need a tunnel.

## Learner assignment

Add `vpn_access` without changing existing endpoint paths or response field names:

1. Extend `Category` and the Jev category Choice criteria with a clear VPN definition.
2. Add a local approved `VPN-001` policy. Require the approved VPN client and service desk
   verification; never disable security controls or request passwords/MFA codes.
3. Extend deterministic mock triage and reply behavior to cover the new category.
4. Add an endpoint test using a synthetic VPN ticket. Assert the category, correct policy ID,
   review rule, and draft-only behavior. Keep all existing tests passing.
5. Explain why adding an enum alone is insufficient: the provider criteria, local policy,
   mocks, and tests must agree. Submit code plus a cleared notebook.

**Week 4:** replace `HelpdeskWorkflow.context()` / `reply()` / `reply_chunks()` generation
orchestration and the injected `ReplyGenerator` implementation with a LangChain prompt/model
pipeline. Retain `TicketRequest`, `TriageResult`, `ReplyRequest`, `ReplyResponse`, endpoint
paths, bearer auth, review rule, policy resolution, rate limiting, and the `delta/done/error`
SSE contract. The Week 3 baseline uses direct async providers only.

## Official provider sources and live verification limits

Documentation checked **22 November 2026** against official sources before implementing (updated for OpenRouter-only access):

- [OpenRouter System One / TypeSafe compatibility](https://openrouter.ai/docs/guides/community/typesafe-sdk):
  `POST https://openrouter.ai/api/v1/systemone` uses the OpenRouter bearer key and accepts
  the typed state/questions contract. The reply adapter uses the same key with chat completions.
- [TypeSafe Choice](https://docs.typesafe.ai/primitives/choice.md): fixed criteria mapping;
  read each choice under its question ID in `answers`. Category and priority are separate
  Choice questions in one request; the application validates both against its enums.
- [Jev Latest on OpenRouter](https://openrouter.ai/~typesafe/jev-latest): use the alias
  `~typesafe/jev-latest` (including `~`). Bare `jev-latest` is also mapped by System One.
- [GPT-4.1 Mini on OpenRouter](https://openrouter.ai/openai/gpt-4.1-mini): suggested reply
  model for this short, policy-based drafting lab. This is a recommendation, not a quality guarantee.
- [OpenRouter chat completion reference](https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion):
  bearer-authenticated chat completions, system/user messages, model selection, text responses.
- [OpenRouter streaming](https://openrouter.ai/docs/api_reference/streaming): SSE data frames,
  content deltas, comment/metadata handling, completion sentinel.
- [OpenRouter errors](https://openrouter.ai/docs/api_reference/errors-and-debugging): check
  embedded errors even under HTTP 200, including errors alongside a completion choice.

**Verified:** documentation contract, implemented request/response parsing, offline mocked
transport tests, local API endpoints, mock startup, and notebook code cells. The Jev adapter
uses OpenRouter's documented System One endpoint. Direct TypeSafe access is not implemented.
**Not performed:** authenticated live Jev classification, OpenRouter completion/streaming,
account entitlement checks, model availability, billing/credits, live latency, or live output
quality. No real provider keys were read or used during verification. Thus official contracts are documentation-verified,
but neither adapter has been confirmed against a paid/authenticated live service in this run.

## Troubleshooting

| Symptom | Resolution |
| --- | --- |
| `python` not found on Windows | Install Python 3.11+ with PATH enabled, reopen PowerShell; if `py` works, use it only for environment creation |
| Uvicorn reports missing gateway key | Edit `.env` and set `GATEWAY_API_KEY`; placeholders/blank keys are rejected |
| `.env` edits appear ignored | Start from the project root; environment variables override `.env`; restart Uvicorn |
| `ModuleNotFoundError: app` | Install editable project and start from its root using the documented `.venv` interpreter |
| Port 8000 in use | Stop the previous server or use `--port 8001`; change notebook `BASE_URL` consistently |
| `401` in Swagger/notebook | Use the same gateway key as the server; rerun the notebook setup cell after `.env` changes; environment variables override `.env`; Swagger Authorize wants the key alone |
| Notebook says the key is missing | Launch Jupyter from the project directory, edit `.env`, and rerun the first cell |
| `422` | Use 1–4000 characters, exact enums, and full typed triage; do not add policy or unknown fields |
| `429` | Wait `Retry-After`; participants sharing one key share quota; restore classroom defaults |
| `502` in live mode | Check provider keys, account access/credits, model ID and network; raw upstream errors are intentionally hidden |
| `504` | Retry later or adjust `PROVIDER_TIMEOUT_SECONDS`; do not assume any draft completed |
| SSE `error` / EOF without `done` | Discard partial output and retry; do not treat HTTP 200 alone as success |
| UI returns 404 or session returns 404 | Restart the updated Uvicorn server; use `/ui/`; rebuild with `npm run build` if dist is missing |
| Viewer key returns 403 | Expected: viewer authentication succeeded, but ticket endpoints require agent permission |
| UI key disappears after refresh | Expected: it is kept only in memory; reconnect with your classroom key |
| SSE seems buffered | Use notebook `httpx.stream` locally; Swagger/proxies can buffer; do not use a tunnel for streaming |
| Notebook imports fail | Install `.[dev,notebook]`, register/select the project kernel, restart the kernel |
| Notebook cannot connect | Keep Uvicorn running, check `/health`, and verify host/port |
| Dependency install cannot reach PyPI | Use an internet connection or pre-download wheels; offline runtime assumes dependencies are already installed |
| Live triage differs from mock | Mock keyword rules are deliberately simple; live decisions vary; evaluate before production |

Frontend references: [React](https://react.dev/learn), [Vite 6](https://v6.vite.dev/guide/), [FastAPI StaticFiles](https://fastapi.tiangolo.com/tutorial/static-files/), [Fetch and readable streams](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).

## Files excluded from GitHub

Only source code, tests, synthetic examples, public UI assets, configuration templates,
and dependency manifests are published. Create `.env` locally from `.env.example` and
choose your own gateway key. Real `.env` files, provider keys, virtual environments,
`node_modules/`, generated `dist/` and `build/` directories, Python package metadata,
caches, logs, and local verification artifacts are excluded. Notebook outputs and
execution counts are cleared in the published notebook. Clear them again before sharing
any notebook you run locally. Keep `package-lock.json` for reproducible npm installs.
