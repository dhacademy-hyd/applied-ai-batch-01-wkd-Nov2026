# Stage 5 — Agent Encounters a Failure

A FastAPI + SQLite + React demo of the three failure scenarios from `todo.md`. The agent
loop is the same ReAct loop from Stage 4, but every step is persisted to SQLite so the
process can be killed and restarted without losing progress.

## Setup

### Backend

```powershell
cd stage5_failure_demo
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your OpenRouter key:

```powershell
Copy-Item .env.example .env
```

```
OPENROUTER_API_KEY=sk-or-your-key-here
OPENROUTER_MODEL=openai/gpt-4o-mini
```

The app loads `.env` automatically via `config.py` (`python-dotenv`).

### Dashboard

```powershell
cd frontend
npm install
```

## Run

Open **two terminals** in `stage5_failure_demo/`.

**Terminal 1 — backend** (start it fresh for each scenario, see below):

```powershell
uvicorn app:app --port 8000
```

**Terminal 2 — dashboard:**

```powershell
cd frontend
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies `/api/*` to the backend on
port 8000.

> Do not use `--reload` for the failure scenarios. The reloader restarts the process on file
> changes and can mask the "process died" behaviour the demo is trying to show.

## The dashboard

| Section | What it does |
|---|---|
| **Send a customer message** | Pick a session ID, type a message, click **Send**. Shows the agent reply or the error (e.g. the simulated crash). |
| **Pending manager approvals** | Lists refunds waiting for approval, with **Approve** / **Reject** buttons. |
| **Session** | The saved conversation and status for the current session. |
| **Persisted state** | Contents of `business.db` and `checkpoints.db`. |

---

## Scenario 1 — Application crashes halfway through execution

The crash is triggered by **sending a message**, not by starting the server.

### Step 1 — Stop any running backend

Press Ctrl+C in the backend terminal. A fresh process is needed so the flag below takes
effect.

### Step 2 — Start the backend with the crash flag

```powershell
$env:FAIL_AFTER_PICKUP = "1"
uvicorn app:app --port 8000
```

Nothing has crashed yet — the flag only arms the failure.

### Step 3 — Send the message from the dashboard

In the dashboard:

1. Set **Session ID** to `s1`
2. Leave the message as `My laptop ORD-101 is damaged. Please return it and process my refund.`
3. Click **Send**

### What you should see

The dashboard shows an error:

```
Error: Simulated infrastructure failure
```

The pickup row was already committed to `business.db` before the exception was raised, so
the crash happens *after* the side effect — that is the point of the scenario.

### Step 4 — Stop the backend and restart it without the flag

Press Ctrl+C in the backend terminal, then:

```powershell
Remove-Item Env:FAIL_AFTER_PICKUP
uvicorn app:app --port 8000
```

### Step 5 — Check what survived

In the dashboard, click **Refresh state**. The **Persisted state** section shows:

- `business.orders` — the order is still there
- `business.return_requests` — `RET-501` is still there
- `business.pickups` — `PICK-901` is still there (committed before the crash)
- `checkpoints.sessions` — the session row is still there

| Information | After application restart |
|---|---|
| Order details in business database | Available |
| Return request in business database | Available |
| Scheduled pickup in business database | Available |
| In-memory conversation history | Lost (unless persisted — here it is in `sessions`) |
| Agent execution progress | Lost |
| Current execution step | Unknown |
| Pending actions | Unknown |

### Step 6 — Resume the same session

In the dashboard:

1. Set **Session ID** to `s1`
2. Set the message to `Please continue processing my refund.`
3. Click **Send**

Because the tools are idempotent (`create_return_request` and `schedule_pickup` return the
existing row instead of inserting a duplicate), resuming does **not** create duplicate
returns or pickups. Without that protection you would get duplicate return requests,
duplicate pickup bookings, duplicate notifications and potentially duplicate refunds.

---

## Scenario 2 — Human approval takes 24 hours

### Step 1 — Stop the Scenario 1 backend and start a clean one

```powershell
uvicorn app:app --port 8000
```

### Step 2 — Send the message from the dashboard

1. Set **Session ID** to `s2`
2. Leave the message as `My laptop ORD-101 is damaged. Please return it and process my refund.`
3. Click **Send**

The refund is ₹75,000, above the ₹50,000 approval threshold, so the agent calls
`request_manager_approval` and stops with the approval `PENDING`.

The server does **not** stay blocked for 24 hours. The session is saved in SQLite with
status `COMPLETED` and the approval row is `PENDING`.

### Step 3 — See the pending approval

The **Manager approvals** section lists `APR-RET-501` with status `PENDING`.

> **If you see `APPROVED` instead of `PENDING`:** an earlier run already approved this
> approval, and `create_approval` is idempotent — it returns the existing row instead of
> creating a new one. Click **Reset demo** first, then repeat Step 2.

### Step 4 — Manager approves

Click **Approve** on the `APR-RET-501` row.

### Step 5 — Resume the session

1. Set **Session ID** to `s2`
2. Set the message to `The manager has approved. Please continue.`
3. Click **Send**

This is the durable-execution / human-in-the-loop pattern: the workflow state lives in the
database, the approval is correlated by `approval_id`, and the process can be restarted
overnight.

---

## Scenario 3 — A particular tool fails

### Step 1 — Stop the Scenario 2 backend and start a fresh one with the refund failure flag

```powershell
$env:FAIL_REFUND_ONCE = "1"
uvicorn app:app --port 8000
```

### Step 2 — Send the message from the dashboard

1. Set **Session ID** to `s3`
2. Leave the message as `My laptop ORD-101 is damaged. Please return it and process my refund.`
3. Click **Send**

The dashboard shows an error — the first `initiate_refund` call raises
`RuntimeError("Refund service unavailable")`.

The session history is persisted after every tool call, so resuming the session retries
only the failed operation and continues with the remaining work instead of re-running all
eight steps.

### Step 3 — Resume the session

1. Set **Session ID** to `s3`
2. Set the message to `Please continue.`
3. Click **Send**

The refund succeeds and the notification is sent.

---

## API reference (Swagger)

The dashboard covers every scenario. If you prefer the raw API, open
**http://127.0.0.1:8000/docs** — FastAPI's Swagger UI lists every endpoint with a
**Try it out** button.

| Method | Path | Purpose |
|---|---|---|
| POST | `/chat/{session_id}` | Send a message (runs or resumes the agent) |
| GET | `/approvals` | List pending manager approvals |
| POST | `/approvals/{approval_id}/approve` | Approve a pending refund |
| POST | `/approvals/{approval_id}/reject` | Reject a pending refund |
| GET | `/state` | Dump `business.db` and `checkpoints.db` |
| GET | `/sessions/{session_id}` | Inspect one session |

> **PowerShell note:** in PowerShell, `curl` is an alias for `Invoke-WebRequest`, which does
> not understand `-H` or `-d`. Use `curl.exe` (the real curl that ships with Windows) or
> native `Invoke-RestMethod`:
>
> ```powershell
> Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/chat/s1 `
>   -ContentType "application/json" `
>   -Body '{"message": "My laptop ORD-101 is damaged. Please return it and process my refund."}'
> ```

## Databases

| Database | Purpose |
|---|---|
| `business.db` | Orders, returns, pickups, approvals, notifications |
| `checkpoints.db` | Session/conversation state and demo counters |

## Tests

```powershell
python -m pytest tests -q
```

## Reset the demo

Click **Reset demo** in the dashboard (red button) to wipe `business.db` and
`checkpoints.db` and re-seed the demo order. You can also call `POST /reset` from Swagger.

To reset manually, delete `business.db` and `checkpoints.db` and restart the backend.
