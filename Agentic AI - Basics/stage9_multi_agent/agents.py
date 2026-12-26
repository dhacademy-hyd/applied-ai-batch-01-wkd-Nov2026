"""Specialized agents implemented as LangGraph subgraphs.

Each agent owns a narrow responsibility and shares the same `RefundState`.
The supervisor delegates to one agent at a time and re-evaluates after each.
"""

import logging
import os
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

import db
import logging_config

logging_config.configure_logging()
logger = logging.getLogger("stage9.agents")


def _trace(state, entry):
    return list(state.get("agent_trace") or []) + [entry]


class RefundState(TypedDict, total=False):
    request: str
    order_id: str
    customer_id: str
    product: str
    refund_amount: float
    order_loaded: bool
    fraud_checked: bool
    fraud_risk: str
    fraud_reason: str
    eligible: bool
    return_id: str
    pickup_id: str
    approved: bool
    product_received: bool
    refund_status: str
    notification_sent: bool
    next_agent: str
    agent_trace: list


# --- Order Agent -----------------------------------------------------------

def order_fetch(state: RefundState):
    order = db.get_order(state["order_id"])
    if not order:
        return {"order_loaded": True, "eligible": False, "agent_trace": _trace(state, "order_agent:not_found")}
    return {
        "order_loaded": True,
        "customer_id": order["customer_id"],
        "product": order["product"],
        "refund_amount": order["amount"],
        "agent_trace": _trace(state, "order_agent:fetched"),
    }


def build_order_agent():
    b = StateGraph(RefundState)
    b.add_node("order_fetch", order_fetch)
    b.add_edge(START, "order_fetch")
    b.add_edge("order_fetch", END)
    return b.compile()


# --- Fraud Review Agent ----------------------------------------------------

def fraud_check(state: RefundState):
    amount = state.get("refund_amount", 0)
    if amount > 100000:
        risk, reason = "HIGH", "Refund amount exceeds high-risk threshold"
    else:
        risk, reason = "LOW", "No suspicious pattern detected"
    db.add_fraud_flag(state["order_id"], risk, reason)
    logging_config.log_event(logger, "fraud.checked", order_id=state["order_id"], risk=risk)
    return {
        "fraud_checked": True,
        "fraud_risk": risk,
        "fraud_reason": reason,
        "agent_trace": _trace(state, f"fraud_agent:{risk}"),
    }


def build_fraud_agent():
    b = StateGraph(RefundState)
    b.add_node("fraud_check", fraud_check)
    b.add_edge(START, "fraud_check")
    b.add_edge("fraud_check", END)
    return b.compile()


# --- Returns Agent ---------------------------------------------------------

def returns_validate(state: RefundState):
    return {"eligible": True, "agent_trace": _trace(state, "returns_agent:eligible")}


def returns_create(state: RefundState):
    ret = db.create_return(state["order_id"])
    return {"return_id": ret["return_id"], "agent_trace": _trace(state, "returns_agent:return_created")}


def returns_pickup(state: RefundState):
    pickup = db.create_pickup(state["return_id"])
    return {"pickup_id": pickup["pickup_id"], "agent_trace": _trace(state, "returns_agent:pickup_scheduled")}


def build_returns_agent():
    b = StateGraph(RefundState)
    b.add_node("returns_validate", returns_validate)
    b.add_node("returns_create", returns_create)
    b.add_node("returns_pickup", returns_pickup)
    b.add_edge(START, "returns_validate")
    b.add_edge("returns_validate", "returns_create")
    b.add_edge("returns_create", "returns_pickup")
    b.add_edge("returns_pickup", END)
    return b.compile()


# --- Refund Agent ----------------------------------------------------------

def refund_approval(state: RefundState):
    if state.get("refund_amount", 0) <= 50000:
        return {"approved": True, "agent_trace": _trace(state, "refund_agent:auto_approved")}

    decision = interrupt(
        {
            "message": "Manager approval required",
            "order_id": state["order_id"],
            "amount": state["refund_amount"],
        }
    )
    return {"approved": bool(decision["approved"]), "agent_trace": _trace(state, "refund_agent:approval_received")}


def refund_verify(state: RefundState):
    return {"product_received": True, "agent_trace": _trace(state, "refund_agent:product_verified")}


def refund_process(state: RefundState):
    if not state.get("approved"):
        return {"refund_status": "REJECTED_BY_MANAGER", "agent_trace": _trace(state, "refund_agent:rejected")}

    if os.getenv("FAIL_REFUND", "0") == "1":
        raise ConnectionError("Refund service unavailable")

    return_id = state.get("return_id")
    if not return_id:
        ret = db.create_return(state["order_id"])
        return_id = ret["return_id"]

    result = db.process_refund(return_id, state["refund_amount"])
    logging_config.log_event(
        logger,
        "refund.processed",
        return_id=state["return_id"],
        idempotency_key=result["idempotency_key"],
    )
    return {"refund_status": result["status"], "agent_trace": _trace(state, "refund_agent:refunded")}


def refund_notify(state: RefundState):
    return_id = state.get("return_id", "unknown")
    db.add_notification(state.get("customer_id", "CUST-1001"), f"Refund processed for {return_id}")
    return {"notification_sent": True, "agent_trace": _trace(state, "refund_agent:notified")}


def build_refund_agent():
    b = StateGraph(RefundState)
    b.add_node("refund_approval", refund_approval)
    b.add_node("refund_verify", refund_verify)
    b.add_node("refund_process", refund_process)
    b.add_node("refund_notify", refund_notify)
    b.add_edge(START, "refund_approval")
    b.add_edge("refund_approval", "refund_verify")
    b.add_edge("refund_verify", "refund_process")
    b.add_edge("refund_process", "refund_notify")
    b.add_edge("refund_notify", END)
    return b.compile()
