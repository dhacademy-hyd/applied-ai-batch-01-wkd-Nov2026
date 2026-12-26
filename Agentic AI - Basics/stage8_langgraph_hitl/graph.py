"""LangGraph refund workflow with human-in-the-loop, failure recovery and idempotency.

The graph is the Stage 7 workflow, extended with:
  * an `interrupt()` in the manager-approval node (Stage 8 Part A)
  * a refund node that can be made to fail once (Stage 8 Part B)
  * an idempotency key on the refund so a retry never refunds twice (Point 9)

Business data lives in business.db; LangGraph checkpoints live in checkpoints.db.
"""

import logging
import os
import sqlite3
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

import db
import logging_config

logging_config.configure_logging()
logger = logging.getLogger("stage8.graph")

CHECKPOINT_DB_PATH = db.CHECKPOINT_DB_PATH


class RefundState(TypedDict, total=False):
    order_id: str
    customer_id: str
    product: str
    refund_amount: float
    eligible: bool
    return_id: str
    pickup_id: str
    approved: bool
    product_received: bool
    refund_status: str
    notification_sent: bool


# --- nodes -----------------------------------------------------------------

def fetch_order(state: RefundState):
    order = db.get_order(state["order_id"])
    if not order:
        return {"eligible": False}
    return {
        "customer_id": "CUST-1001",
        "product": order["product"],
        "refund_amount": order["amount"],
    }


def validate_return(state: RefundState):
    return {"eligible": True}


def create_return(state: RefundState):
    ret = db.create_return(state["order_id"])
    return {"return_id": ret["return_id"]}


def schedule_pickup(state: RefundState):
    pickup = db.create_pickup(state["return_id"])
    return {"pickup_id": pickup["pickup_id"]}


def manager_approval(state: RefundState):
    """Pause the workflow until a human submits an approval decision."""
    decision = interrupt(
        {
            "message": "Manager approval required",
            "order_id": state["order_id"],
            "amount": state["refund_amount"],
        }
    )
    return {"approved": bool(decision["approved"])}


def wait_for_product(state: RefundState):
    return {"product_received": True}


def verify_product(state: RefundState):
    return {"product_received": True}


def initiate_refund(state: RefundState):
    if os.getenv("FAIL_REFUND", "0") == "1":
        raise ConnectionError("Refund service unavailable")

    result = db.process_refund(state["return_id"], state["refund_amount"])
    logging_config.log_event(
        logger,
        "refund.processed",
        return_id=state["return_id"],
        idempotency_key=result["idempotency_key"],
        status=result["status"],
    )
    return {"refund_status": result["status"]}


def notify_customer(state: RefundState):
    db.add_notification("CUST-1001", f"Refund processed for {state['return_id']}")
    return {"notification_sent": True}


def explain_rejection(state: RefundState):
    return {"refund_status": "REJECTED_INELIGIBLE"}


def handle_rejected_refund(state: RefundState):
    return {"refund_status": "REJECTED_BY_MANAGER"}


def escalate_for_review(state: RefundState):
    return {"refund_status": "ESCALATED"}


# --- routing ---------------------------------------------------------------

def check_eligibility(state: RefundState):
    return "create_return" if state.get("eligible") else "explain_rejection"


def check_approval_required(state: RefundState):
    return "manager_approval" if state["refund_amount"] > 50000 else "wait_for_product"


def check_approved(state: RefundState):
    return "wait_for_product" if state.get("approved") else "handle_rejected_refund"


def check_verification(state: RefundState):
    return "initiate_refund" if state.get("product_received") else "escalate_for_review"


# --- graph -----------------------------------------------------------------

def build_graph():
    db.init_business_db()

    builder = StateGraph(RefundState)

    for name, fn in [
        ("fetch_order", fetch_order),
        ("validate_return", validate_return),
        ("create_return", create_return),
        ("schedule_pickup", schedule_pickup),
        ("manager_approval", manager_approval),
        ("wait_for_product", wait_for_product),
        ("verify_product", verify_product),
        ("initiate_refund", initiate_refund),
        ("notify_customer", notify_customer),
        ("explain_rejection", explain_rejection),
        ("handle_rejected_refund", handle_rejected_refund),
        ("escalate_for_review", escalate_for_review),
    ]:
        builder.add_node(name, fn)

    builder.add_edge(START, "fetch_order")
    builder.add_edge("fetch_order", "validate_return")
    builder.add_conditional_edges(
        "validate_return",
        check_eligibility,
        {"create_return": "create_return", "explain_rejection": "explain_rejection"},
    )
    builder.add_edge("explain_rejection", END)
    builder.add_edge("create_return", "schedule_pickup")
    builder.add_conditional_edges(
        "schedule_pickup",
        check_approval_required,
        {"manager_approval": "manager_approval", "wait_for_product": "wait_for_product"},
    )
    builder.add_conditional_edges(
        "manager_approval",
        check_approved,
        {"wait_for_product": "wait_for_product", "handle_rejected_refund": "handle_rejected_refund"},
    )
    builder.add_edge("handle_rejected_refund", END)
    builder.add_edge("wait_for_product", "verify_product")
    builder.add_conditional_edges(
        "verify_product",
        check_verification,
        {"initiate_refund": "initiate_refund", "escalate_for_review": "escalate_for_review"},
    )
    builder.add_edge("escalate_for_review", END)
    builder.add_edge("initiate_refund", "notify_customer")
    builder.add_edge("notify_customer", END)

    connection = sqlite3.connect(CHECKPOINT_DB_PATH, check_same_thread=False)
    checkpointer = SqliteSaver(connection)
    return builder.compile(checkpointer=checkpointer)


def reset_checkpoints():
    """Delete all LangGraph checkpoints so every thread starts fresh."""
    with sqlite3.connect(CHECKPOINT_DB_PATH) as conn:
        for table in ("checkpoints", "writes"):
            try:
                conn.execute(f"DELETE FROM {table}")
            except sqlite3.OperationalError:
                pass
    return {"status": "reset"}
