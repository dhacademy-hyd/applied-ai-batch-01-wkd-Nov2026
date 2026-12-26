"""Business tools for the Stage 5 failure demo.

Each tool is a LangChain `@tool` backed by business.db. The demo can inject
three failures via environment variables:

  FAIL_AFTER_PICKUP=1   Scenario 1 - crash right after the pickup is committed
  FAIL_REFUND_ONCE=1    Scenario 3 - the refund API is unavailable on the first call
  APPROVAL_DELAY=1      Scenario 2 - approval stays PENDING until a human approves it
"""

import os

from langchain_core.tools import tool

import db


def _flag(name):
    return os.getenv(name, "0") == "1"


@tool
def get_order_details(order_id: str):
    """Retrieve customer order details."""
    order = db.get_order(order_id)
    return order or {"error": f"Order {order_id} not found"}


@tool
def check_return_eligibility(order_id: str):
    """Check whether an order is eligible for return."""
    order = db.get_order(order_id)
    if not order:
        return {"eligible": False, "reason": "Order not found"}
    return {"eligible": True, "return_window_days": 7}


@tool
def get_refund_policy(order_id: str):
    """Retrieve the refund policy that applies to an order."""
    order = db.get_order(order_id)
    amount = order["amount"] if order else 0
    return {
        "refund_amount": amount,
        "manager_approval_required": amount > 50000,
        "approval_threshold": 50000,
    }


@tool
def create_return_request(order_id: str, reason: str = "Damaged product"):
    """Create a return request for an order. Idempotent per order."""
    return db.create_return(order_id, reason)


@tool
def schedule_pickup(return_id: str):
    """Schedule a pickup for a return request. Idempotent per return."""
    pickup = db.create_pickup(return_id)
    print(f"Pickup scheduled: {pickup['pickup_id']}")

    if _flag("FAIL_AFTER_PICKUP"):
        # The pickup row is already committed. Now the process dies.
        raise RuntimeError("Simulated infrastructure failure")

    return pickup


@tool
def check_pickup_status(pickup_id: str):
    """Check the status of a scheduled pickup."""
    with db.connect_business() as conn:
        row = conn.execute("SELECT * FROM pickups WHERE pickup_id = ?", (pickup_id,)).fetchone()
    return dict(row) if row else {"error": f"Pickup {pickup_id} not found"}


@tool
def request_manager_approval(return_id: str, amount: float):
    """Request manager approval for a refund above the approval threshold."""
    return db.create_approval(return_id, amount)


@tool
def initiate_refund(return_id: str):
    """Initiate the refund for an approved return."""
    approval = db.get_approval_by_return(return_id)
    if approval and approval["status"] != "APPROVED":
        return {"error": "Manager approval is still pending", "status": "BLOCKED"}

    if _flag("FAIL_REFUND_ONCE") and db.bump_counter("refund_attempts") == 1:
        raise RuntimeError("Refund service unavailable")

    return {"return_id": return_id, "status": "REFUND_INITIATED"}


@tool
def send_notification(customer_id: str, message: str):
    """Send a notification to the customer."""
    return db.add_notification(customer_id, message)


ALL_TOOLS = [
    get_order_details,
    check_return_eligibility,
    get_refund_policy,
    create_return_request,
    schedule_pickup,
    check_pickup_status,
    request_manager_approval,
    initiate_refund,
    send_notification,
]
