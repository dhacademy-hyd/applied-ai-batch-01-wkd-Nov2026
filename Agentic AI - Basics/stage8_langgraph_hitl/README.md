# Stage 8 — Human Approval and Failure Recovery

A FastAPI + LangGraph + SQLite + React demo of the two Stage 8 scenarios:

- **Part A — Human-in-the-loop:** the workflow pauses at `manager_approval` via `interrupt()`,
  the server can be shut down and restarted, and the workflow resumes with
  `Command(resume={"approved": True})`.
- **Part B — Failure recovery:** the refund node raises `ConnectionError`; after the service is
  restored, `invoke(None)` retries only the failed node and continues.

## Setup

### Backend

Create a virtual environment inside `stage8_langgraph_hitl/` so its dependencies do not
conflict with other projects:

```powershell
cd stage8_langgraph_hitl
python -m venv .venv
.venv\Scripts\Activate.ps1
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

Open **two terminals** in `stage8_langgraph_hitl/`.

**Terminal 1 — backend** (with the `.venv` activated):

```powershell
.venv\Scripts\Activate.ps1
uvicorn app:app --port 8000
```

**Terminal 2 — dashboard:**

```powershell
cd frontend
npm run dev
```

Open **http://localhost:5174**. The Vite dev server proxies `/api/*` to the backend on
port 8000.

## The dashboard

| Section | What it does |
|---|---|
| **Start a refund workflow** | Thread ID + Order ID, **Start**, **Refresh status**, **Load history**. |
| **Pending approvals** | Lists refunds waiting for approval, with **Approve** / **Reject** buttons. |
| **Workflow status** | Current status, next node, interrupt payload, and a **Resume failed step** button when the workflow is `RUNNING`. |
| **Checkpoint history** | The `get_state_history` snapshots. |

---

## Part A — Human approval

### Step 1 — Start the workflow

In the dashboard:

1. Set **Thread ID** to `refund-101`
2. Set **Order ID** to `ORD-101`
3. Click **Start**

The **Workflow status** section shows `INTERRUPTED` with the interrupt payload:

```json
{"message": "Manager approval required", "order_id": "ORD-101", "amount": 75000}
```

### Step 2 — Stop the backend and restart it

Press Ctrl+C in the backend terminal, then:

```powershell
uvicorn app:app --port 8000
```

### Step 3 — Check the state is still there

In the dashboard, click **Refresh status**. The status is still `INTERRUPTED` with the same
interrupt payload.

### Step 4 — Approve as the manager

Click **Approve** in the **Workflow status** section (or on the `APR-RET-501` row in
**Pending approvals**).

The workflow resumes from the interrupted node and runs to completion
(`refund_status: REFUNDED`, `notification_sent: true`).

To reject instead, click **Reject**.

---

## Part B — Failure recovery

### Step 1 — Start the backend with the refund failure flag

```powershell
$env:FAIL_REFUND = "1"
uvicorn app:app --port 8000
```

### Step 2 — Start a new workflow

In the dashboard:

1. Set **Thread ID** to `refund-102`
2. Set **Order ID** to `ORD-101`
3. Click **Start**

It pauses at manager approval.

### Step 3 — Approve it

Click **Approve**. The refund node raises `ConnectionError("Refund service unavailable")` and
the dashboard shows an error. The checkpoint is saved at the failed node.

### Step 4 — Restore the service and restart the backend

Press Ctrl+C in the backend terminal, then:

```powershell
Remove-Item Env:FAIL_REFUND
uvicorn app:app --port 8000
```

### Step 5 — Resume

In the dashboard, click **Refresh status** — the workflow is `RUNNING` with
`next: initiate_refund`. Click **Resume failed step**.

Only the failed `initiate_refund` node is retried; `notify_customer` then runs and the
workflow completes.

---

## Inspect checkpoints

In the dashboard, click **Load history** to see the `get_state_history` snapshots.

The table is LangGraph's internal step history, newest first:

| Column | Meaning |
|---|---|
| **Step** | LangGraph's step counter (`-1` is the initial state before any node ran) |
| **Completed node** | The node that finished to produce this checkpoint |
| **Next node** | The node that will run next (`—` means the workflow is complete) |
| **Refund status** | `values.refund_status` at that point (`—` until the refund node runs) |

So a completed run looks like:

| Step | Completed node | Next node | Refund status |
|---|---|---|---|
| 9 | notify_customer | — | REFUNDED |
| 8 | initiate_refund | notify_customer | REFUNDED |
| 7 | verify_product | initiate_refund | — |
| 6 | wait_for_product | verify_product | — |
| 5 | manager_approval | wait_for_product | — |
| 4 | schedule_pickup | manager_approval | — |
| 3 | create_return | schedule_pickup | — |
| 2 | validate_return | create_return | — |
| 1 | fetch_order | validate_return | — |
| 0 | — | fetch_order | — |
| -1 | — | __start__ | — |

> **This is not the same as the "Expected execution logs" below.** The checkpoint table is
> LangGraph's internal state history (one row per graph step). The execution logs are a
> narrative timeline of the classroom demo, including the server restart and the simulated
> failure — those events do not appear as separate checkpoints.

## Expected execution logs

```
[10:00:01] Order retrieved             SUCCESS
[10:00:02] Eligibility verified        SUCCESS
[10:00:03] Return request created      SUCCESS
[10:00:04] Pickup scheduled            SUCCESS
[10:00:05] Manager approval            WAITING

---------- APPLICATION RESTARTED ----------

[14:00:01] Workflow state restored     SUCCESS
[14:00:02] Manager approval            APPROVED
[14:00:03] Product received            VERIFIED
[14:00:04] Refund API                  FAILED

---------- SERVICE RESTORED --------------

[14:10:01] Workflow state restored     SUCCESS
[14:10:02] Refund API                  SUCCESS
[14:10:03] Customer notified           SUCCESS
[14:10:04] Workflow completed          SUCCESS
```

## API reference (Swagger)

The dashboard covers every scenario. If you prefer the raw API, open
**http://127.0.0.1:8000/docs** — FastAPI's Swagger UI lists every endpoint with a
**Try it out** button.

| Method | Path | Purpose |
|---|---|---|
| POST | `/refund/{thread_id}` | Start the workflow |
| GET | `/refund/{thread_id}` | Inspect status, next node, interrupts, state |
| POST | `/refund/{thread_id}/approve` | Resume with `{"approved": true}` |
| POST | `/refund/{thread_id}/reject` | Resume with `{"approved": false}` |
| POST | `/refund/{thread_id}/resume` | Retry a failed node |
| GET | `/refund/{thread_id}/history` | Checkpoint history |
| GET | `/approvals` | Pending manager approvals |
| POST | `/approvals/{approval_id}/approve` | Approve in business DB |
| POST | `/approvals/{approval_id}/reject` | Reject in business DB |
| GET | `/state` | Dump business state |

> **PowerShell note:** in PowerShell, `curl` is an alias for `Invoke-WebRequest`, which does
> not understand `-H` or `-d`. Use `curl.exe` (the real curl that ships with Windows) or
> native `Invoke-RestMethod`.

## Databases

| Database | Purpose |
|---|---|
| `business.db` | Orders, returns, pickups, approvals, refunds, notifications |
| `checkpoints.db` | LangGraph state and execution progress |

## Idempotency

The refund is keyed by `refund-{return_id}`. Retrying the refund node after a crash returns the
previous result instead of refunding twice.

## Tests

```powershell
python -m pytest tests -q
```

## Reset the demo

Click **Reset demo** in the dashboard (red button) to wipe `business.db` and
`checkpoints.db` and clear all LangGraph checkpoints. You can also call `POST /reset` from
Swagger.

To reset manually, delete `business.db` and `checkpoints.db` and restart the backend.
