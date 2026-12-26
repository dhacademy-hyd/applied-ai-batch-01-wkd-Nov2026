"""Pytest tests for the Stage 5 failure demo (tool-call assertions)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import db
import tools


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE5_BUSINESS_DB", str(tmp_path / "business.db"))
    monkeypatch.setenv("STAGE5_CHECKPOINT_DB", str(tmp_path / "checkpoints.db"))
    import importlib

    importlib.reload(db)
    importlib.reload(tools)
    db.init_db()
    yield


def test_order_lookup():
    order = tools.get_order_details.invoke({"order_id": "ORD-101"})
    assert order["product"] == "Lenovo Laptop"
    assert order["amount"] == 75000


def test_return_creation_is_idempotent():
    first = tools.create_return_request.invoke({"order_id": "ORD-101"})
    second = tools.create_return_request.invoke({"order_id": "ORD-101"})
    assert first["return_id"] == second["return_id"] == "RET-501"


def test_pickup_is_idempotent():
    ret = tools.create_return_request.invoke({"order_id": "ORD-101"})
    first = tools.schedule_pickup.invoke({"return_id": ret["return_id"]})
    second = tools.schedule_pickup.invoke({"return_id": ret["return_id"]})
    assert first["pickup_id"] == second["pickup_id"] == "PICK-901"


def test_refund_blocked_until_approved():
    ret = tools.create_return_request.invoke({"order_id": "ORD-101"})
    tools.request_manager_approval.invoke({"return_id": ret["return_id"], "amount": 75000})
    blocked = tools.initiate_refund.invoke({"return_id": ret["return_id"]})
    assert blocked["status"] == "BLOCKED"

    db.approve(f"APR-{ret['return_id']}")
    ok = tools.initiate_refund.invoke({"return_id": ret["return_id"]})
    assert ok["status"] == "REFUND_INITIATED"


def test_crash_after_pickup_commit(monkeypatch):
    ret = tools.create_return_request.invoke({"order_id": "ORD-101"})
    monkeypatch.setenv("FAIL_AFTER_PICKUP", "1")
    with pytest.raises(RuntimeError, match="Simulated infrastructure failure"):
        tools.schedule_pickup.invoke({"return_id": ret["return_id"]})

    # The pickup row survived the crash.
    assert db.get_pickup_by_return(ret["return_id"])["pickup_id"] == "PICK-901"


def test_refund_fails_once_then_succeeds(monkeypatch):
    ret = tools.create_return_request.invoke({"order_id": "ORD-101"})
    tools.request_manager_approval.invoke({"return_id": ret["return_id"], "amount": 75000})
    db.approve(f"APR-{ret['return_id']}")
    monkeypatch.setenv("FAIL_REFUND_ONCE", "1")

    with pytest.raises(RuntimeError, match="Refund service unavailable"):
        tools.initiate_refund.invoke({"return_id": ret["return_id"]})

    ok = tools.initiate_refund.invoke({"return_id": ret["return_id"]})
    assert ok["status"] == "REFUND_INITIATED"
