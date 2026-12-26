"""FastAPI app for the Stage 5 failure demo.

Endpoints:
  POST /chat/{session_id}              send a message (runs or resumes the agent)
  GET  /approvals                      list pending manager approvals
  POST /approvals/{approval_id}/approve
  POST /approvals/{approval_id}/reject
  POST /approve/{approval_id}          legacy alias for approve
  GET  /state                          dump business + checkpoint state
  GET  /sessions/{session_id}          inspect one session
"""

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import agent
import config
import db
import logging_config

logging_config.configure_logging()
logger = logging.getLogger("stage5.app")

app = FastAPI(title="Stage 5 - Agent Failure Demo")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


@app.on_event("startup")
def startup():
    db.init_db()


@app.get("/")
def root():
    return {
        "service": "Stage 5 - Agent Failure Demo",
        "docs": "/docs",
        "endpoints": {
            "POST /chat/{session_id}": "Send a message (runs or resumes the agent)",
            "GET /approvals": "List pending manager approvals",
            "POST /approvals/{approval_id}/approve": "Approve a pending refund",
            "POST /approvals/{approval_id}/reject": "Reject a pending refund",
            "GET /state": "Dump business + checkpoint state",
            "GET /sessions/{session_id}": "Inspect one session",
            "POST /reset": "Wipe both databases and re-seed the demo order",
        },
    }


@app.post("/chat/{session_id}")
def chat(session_id: str, req: ChatRequest):
    logging_config.log_event(logger, "chat.request", session_id=session_id)
    try:
        return agent.run_session(session_id, req.message)
    except Exception as exc:
        logging_config.log_event(logger, "chat.failed", session_id=session_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/approvals")
def approvals(include_all: bool = False):
    rows = db.list_all_approvals() if include_all else db.list_pending_approvals()
    return [
        {
            "id": a["approval_id"],
            "approval_id": a["approval_id"],
            "order_id": a["order_id"],
            "return_id": a["return_id"],
            "amount": a["amount"],
            "status": a["status"],
        }
        for a in rows
    ]


@app.post("/approvals/{approval_id}/approve")
def approve_approval(approval_id: str):
    approval = db.approve(approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    logging_config.log_event(logger, "approval.approved", approval_id=approval_id)
    return approval


@app.post("/approvals/{approval_id}/reject")
def reject_approval(approval_id: str):
    approval = db.reject(approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    logging_config.log_event(logger, "approval.rejected", approval_id=approval_id)
    return approval


@app.post("/approve/{approval_id}")
def approve(approval_id: str):
    return approve_approval(approval_id)


@app.post("/reset")
def reset():
    logging_config.log_event(logger, "demo.reset")
    return db.reset_db()


@app.get("/state")
def state():
    return db.dump_state()


@app.get("/sessions/{session_id}")
def session(session_id: str):
    row = db.get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    return row
