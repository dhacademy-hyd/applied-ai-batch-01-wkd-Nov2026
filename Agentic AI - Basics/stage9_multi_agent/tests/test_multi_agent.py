"""Pytest tests for the Stage 9 multi-agent demo (tool-call / agent assertions)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture(autouse=True)
def fresh_dbs(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE9_BUSINESS_DB", str(tmp_path / "business.db"))
    monkeypatch.setenv("STAGE9_CHECKPOINT_DB", str(tmp_path / "checkpoints.db"))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    import importlib

    import agents
    import db
    import supervisor

    importlib.reload(db)
    importlib.reload(agents)
    importlib.reload(supervisor)
    yield


def _graph():
    import supervisor

    return supervisor.build_supervisor_graph()


def test_supervisor_delegates_to_all_agents():
    from langgraph.types import Command

    g = _graph()
    cfg = {"configurable": {"thread_id": "t-multi"}}
    result = g.invoke({"order_id": "ORD-101"}, config=cfg, durability="sync")
    assert "__interrupt__" in result

    final = g.invoke(Command(resume={"approved": True}), config=cfg)
    trace = final["agent_trace"]

    assert any(t.startswith("supervisor->order_agent") for t in trace)
    assert any(t.startswith("supervisor->fraud_agent") for t in trace)
    assert any(t.startswith("supervisor->returns_agent") for t in trace)
    assert any(t.startswith("supervisor->refund_agent") for t in trace)
    assert final["refund_status"] == "REFUNDED"
    assert final["notification_sent"] is True


def test_fraud_agent_flags_high_amount():
    import agents
    import db

    db.init_business_db()
    g = agents.build_fraud_agent()
    out = g.invoke({"order_id": "ORD-101", "refund_amount": 150000})
    assert out["fraud_risk"] == "HIGH"


def test_low_amount_auto_approved():
    import agents
    import db

    db.init_business_db()
    g = agents.build_refund_agent()
    out = g.invoke(
        {
            "order_id": "ORD-102",
            "return_id": "RET-501",
            "refund_amount": 1500,
            "customer_id": "CUST-1002",
        }
    )
    assert out["approved"] is True
    assert out["refund_status"] == "REFUNDED"


def test_refund_idempotent_across_retries():
    import db

    db.init_business_db()
    first = db.process_refund("RET-501", 75000)
    second = db.process_refund("RET-501", 75000)
    assert first["idempotency_key"] == second["idempotency_key"] == "refund-RET-501"
    with db.connect_business() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM refunds").fetchone()["n"]
    assert count == 1
