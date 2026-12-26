"""Pytest tests for the Stage 8 LangGraph HITL + failure recovery demo."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture(autouse=True)
def fresh_dbs(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE8_BUSINESS_DB", str(tmp_path / "business.db"))
    monkeypatch.setenv("STAGE8_CHECKPOINT_DB", str(tmp_path / "checkpoints.db"))
    import importlib

    import db
    import graph

    importlib.reload(db)
    importlib.reload(graph)
    yield


def _graph():
    import graph

    return graph.build_graph()


def test_hitl_interrupt_and_resume():
    from langgraph.types import Command

    g = _graph()
    cfg = {"configurable": {"thread_id": "t-hitl"}}
    result = g.invoke({"order_id": "ORD-101"}, config=cfg, durability="sync")
    assert "__interrupt__" in result

    snap = g.get_state(cfg)
    assert snap.next == ("manager_approval",)

    final = g.invoke(Command(resume={"approved": True}), config=cfg)
    assert final["refund_status"] == "REFUNDED"
    assert final["notification_sent"] is True


def test_rejection_path():
    from langgraph.types import Command

    g = _graph()
    cfg = {"configurable": {"thread_id": "t-reject"}}
    g.invoke({"order_id": "ORD-101"}, config=cfg, durability="sync")
    final = g.invoke(Command(resume={"approved": False}), config=cfg)
    assert final["refund_status"] == "REJECTED_BY_MANAGER"


def test_failure_recovery_retries_only_failed_node(monkeypatch):
    from langgraph.types import Command

    g = _graph()
    cfg = {"configurable": {"thread_id": "t-fail"}}
    g.invoke({"order_id": "ORD-101"}, config=cfg, durability="sync")

    monkeypatch.setenv("FAIL_REFUND", "1")
    with pytest.raises(ConnectionError, match="Refund service unavailable"):
        g.invoke(Command(resume={"approved": True}), config=cfg)

    snap = g.get_state(cfg)
    assert snap.next == ("initiate_refund",)

    monkeypatch.delenv("FAIL_REFUND")
    final = g.invoke(None, config=cfg)
    assert final["refund_status"] == "REFUNDED"
    assert final["notification_sent"] is True


def test_refund_is_idempotent():
    import db

    db.init_business_db()
    first = db.process_refund("RET-501", 75000)
    second = db.process_refund("RET-501", 75000)
    assert first["idempotency_key"] == second["idempotency_key"] == "refund-RET-501"
    assert first["status"] == second["status"] == "REFUNDED"

    with db.connect_business() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM refunds").fetchone()["n"]
    assert count == 1
