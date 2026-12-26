"""FastAPI app for the Stage 8 human-in-the-loop + failure-recovery demo.

Endpoints:
  POST /refund/{thread_id}            start the workflow
  GET  /refund/{thread_id}            inspect status (interrupted? next node? values)
  POST /refund/{thread_id}/approve    resume with {"approved": true}
  POST /refund/{thread_id}/reject     resume with {"approved": false}
  POST /refund/{thread_id}/resume     retry the failed node (invoke(None))
  GET  /refund/{thread_id}/history    checkpoint history
  GET  /approvals                     pending manager approvals (dashboard)
  POST /approvals/{approval_id}/approve
  POST /approvals/{approval_id}/reject
  GET  /state                         business + checkpoint state
"""

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command

import config
import db
import graph as g
import logging_config

logging_config.configure_logging()
logger = logging.getLogger("stage8.app")

app = FastAPI(title="Stage 8 - LangGraph HITL + Failure Recovery")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_compiled = None


def get_graph():
    global _compiled
    if _compiled is None:
        _compiled = g.build_graph()
    return _compiled


def _config(thread_id):
    return {"configurable": {"thread_id": thread_id}}


def _status(thread_id):
    compiled = get_graph()
    snapshot = compiled.get_state(_config(thread_id))
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="Thread not found")

    interrupts = []
    for task in snapshot.tasks:
        for intr in getattr(task, "interrupts", ()) or ():
            interrupts.append({"value": intr.value, "id": intr.id})

    return {
        "thread_id": thread_id,
        "next": list(snapshot.next),
        "values": snapshot.values,
        "interrupts": interrupts,
        "status": "INTERRUPTED" if interrupts else ("COMPLETED" if not snapshot.next else "RUNNING"),
    }


@app.post("/refund/{thread_id}")
def start(thread_id: str, order_id: str = "ORD-101"):
    compiled = get_graph()
    logging_config.log_event(logger, "workflow.start", thread_id=thread_id, order_id=order_id)
    try:
        result = compiled.invoke(
            {"order_id": order_id}, config=_config(thread_id), durability="sync"
        )
    except Exception as exc:
        logging_config.log_event(logger, "workflow.failed", thread_id=thread_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
    return {"result": result, "status": _status(thread_id)}


@app.get("/refund/{thread_id}")
def status(thread_id: str):
    return _status(thread_id)


@app.post("/refund/{thread_id}/approve")
def approve(thread_id: str):
    compiled = get_graph()
    logging_config.log_event(logger, "workflow.approve", thread_id=thread_id)
    try:
        result = compiled.invoke(
            Command(resume={"approved": True}), config=_config(thread_id)
        )
    except Exception as exc:
        logging_config.log_event(logger, "workflow.failed", thread_id=thread_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
    return {"result": result, "status": _status(thread_id)}


@app.post("/refund/{thread_id}/reject")
def reject(thread_id: str):
    compiled = get_graph()
    logging_config.log_event(logger, "workflow.reject", thread_id=thread_id)
    try:
        result = compiled.invoke(
            Command(resume={"approved": False}), config=_config(thread_id)
        )
    except Exception as exc:
        logging_config.log_event(logger, "workflow.failed", thread_id=thread_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
    return {"result": result, "status": _status(thread_id)}


@app.post("/refund/{thread_id}/resume")
def resume(thread_id: str):
    compiled = get_graph()
    logging_config.log_event(logger, "workflow.resume", thread_id=thread_id)
    try:
        result = compiled.invoke(None, config=_config(thread_id))
    except Exception as exc:
        logging_config.log_event(logger, "workflow.failed", thread_id=thread_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
    return {"result": result, "status": _status(thread_id)}


@app.get("/refund/{thread_id}/history")
def history(thread_id: str):
    compiled = get_graph()
    snapshots = []
    for snap in compiled.get_state_history(_config(thread_id)):
        snapshots.append(
            {
                "step": snap.metadata.get("step"),
                "next": list(snap.next),
                "values": snap.values,
            }
        )
    return {"thread_id": thread_id, "checkpoints": snapshots}


@app.get("/approvals")
def approvals():
    return [
        {
            "id": a["approval_id"],
            "approval_id": a["approval_id"],
            "order_id": a["order_id"],
            "return_id": a["return_id"],
            "amount": a["amount"],
            "status": a["status"],
        }
        for a in db.list_pending_approvals()
    ]


@app.post("/approvals/{approval_id}/approve")
def approve_approval(approval_id: str):
    with db.connect_business() as conn:
        cur = conn.execute(
            "UPDATE approvals SET status = 'APPROVED' WHERE approval_id = ?", (approval_id,)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Approval not found")
    logging_config.log_event(logger, "approval.approved", approval_id=approval_id)
    return {"approval_id": approval_id, "status": "APPROVED"}


@app.post("/approvals/{approval_id}/reject")
def reject_approval(approval_id: str):
    with db.connect_business() as conn:
        cur = conn.execute(
            "UPDATE approvals SET status = 'REJECTED' WHERE approval_id = ?", (approval_id,)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Approval not found")
    logging_config.log_event(logger, "approval.rejected", approval_id=approval_id)
    return {"approval_id": approval_id, "status": "REJECTED"}


@app.post("/reset")
def reset():
    logging_config.log_event(logger, "demo.reset")
    db.reset_db()
    g.reset_checkpoints()
    global _compiled
    _compiled = None
    return {"status": "reset"}


@app.get("/state")
def state():
    return {"business": db.dump_business()}
