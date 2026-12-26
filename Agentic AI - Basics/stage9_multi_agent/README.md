# Stage 9 — Multi-Agent Systems

A FastAPI + LangGraph + SQLite + React demo of a supervisor agent delegating to
specialized subgraph agents.

## Architecture

```
Customer -> FastAPI -> Supervisor Agent
                          |-- Order Agent        (order APIs)
                          |-- Fraud Review Agent (risk services)
                          |-- Returns Agent      (logistics APIs)
                          |-- Refund Agent       (approval + payment services)
                          |
                    Shared Workflow State
                          |
                    Persistent Checkpoints (checkpoints.db)
                          |
                    Customer Response
```

## Agent responsibilities

| Agent | Responsibility |
|---|---|
| Supervisor Agent | Understand the request and delegate work |
| Order Agent | Retrieve and investigate order information |
| Returns Agent | Handle return eligibility and logistics |
| Fraud Review Agent | Investigate suspicious return patterns |
| Refund Agent | Coordinate approved refund processing |

## Databases

| Database | Purpose |
|---|---|
| `business.db` | Orders, returns, pickups, approvals, refunds, fraud flags |
| `checkpoints.db` | LangGraph state and execution progress |

## Setup

### Backend

Create a virtual environment inside `stage9_multi_agent/` so its dependencies do not
conflict with other projects:

```powershell
cd stage9_multi_agent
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

The app loads `.env` automatically via `config.py` (`python-dotenv`). The supervisor uses
the LLM router when the key is set, and falls back to the deterministic rule-based router
otherwise.

### Dashboard

```powershell
cd frontend
npm install
```

## Run

Open **two terminals** in `stage9_multi_agent/`.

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

Open **http://localhost:5173**. The Vite dev server proxies `/api/*` to the backend on
port 8000.

## The dashboard

| Section | What it does |
|---|---|
| **Start a refund workflow** | Thread ID + Order ID, **Start**, **Refresh status**. |
| **Pending approvals** | Lists refunds waiting for approval, with **Approve** / **Reject** buttons. |
| **Workflow status** | Current status, next node, interrupt payload, and a **Resume failed step** button when the workflow is `RUNNING`. |

## Demo flow

1. In the dashboard, set **Thread ID** to `refund-101` and **Order ID** to `ORD-101`, then
   click **Start**.
2. The supervisor routes through Order -> Fraud -> Returns -> Refund agents.
3. The Refund Agent pauses at `manager_approval` (₹75,000 > ₹50,000 threshold).
4. Click **Approve**.
5. The workflow resumes and completes (`refund_status: REFUNDED`).

## API reference (Swagger)

The dashboard covers the demo. If you prefer the raw API, open
**http://127.0.0.1:8000/docs** — FastAPI's Swagger UI lists every endpoint with a
**Try it out** button.

| Method | Path | Purpose |
|---|---|---|
| POST | `/refund/{thread_id}?order_id=ORD-101` | Start the multi-agent workflow |
| GET | `/refund/{thread_id}` | Inspect status, next node, interrupts, state |
| POST | `/refund/{thread_id}/approve` | Resume with `{"approved": true}` |
| POST | `/refund/{thread_id}/reject` | Resume with `{"approved": false}` |
| POST | `/refund/{thread_id}/resume` | Retry a failed node |
| GET | `/refund/{thread_id}/history` | Checkpoint history |
| GET | `/approvals` | Pending manager approvals |
| POST | `/approvals/{approval_id}/approve` | Approve in business DB |
| POST | `/approvals/{approval_id}/reject` | Reject in business DB |
| GET | `/state` | Dump business state |

## Reset the demo

Click **Reset demo** in the dashboard (red button) to wipe `business.db` and
`checkpoints.db` and clear all LangGraph checkpoints. You can also call `POST /reset` from
Swagger.

To reset manually, delete `business.db` and `checkpoints.db` and restart the backend.

## Tests

```powershell
python -m pytest tests -q
```

## Notes

- Multi-agent systems are optional. A well-designed single agent with deterministic
  workflows is often sufficient and cheaper to operate.
- The supervisor uses an LLM router when `OPENROUTER_API_KEY` is set in `.env`, and falls back
  to a deterministic rule-based router otherwise (so tests and offline demos work).
- Refunds are idempotent via the `refund-{return_id}` idempotency key.
