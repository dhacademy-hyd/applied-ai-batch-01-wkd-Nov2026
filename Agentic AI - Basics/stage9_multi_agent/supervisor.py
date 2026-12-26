"""Supervisor agent that delegates to specialized subgraph agents.

The supervisor decides which agent should act next based on the shared state.
It can use an LLM when OPENROUTER_API_KEY is set; otherwise it falls back to a
deterministic rule-based router so the demo and tests run offline.
"""

import logging
import os
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

import agents
import config
import db
import logging_config

logging_config.configure_logging()
logger = logging.getLogger("stage9.supervisor")

CHECKPOINT_DB_PATH = db.CHECKPOINT_DB_PATH


def _allowed_agents(state):
    """Agents that are safe to run given the current state.

    The LLM router is free to pick any agent, but it must not skip prerequisites:
    the refund agent needs a return_id, the returns agent needs an order, etc.
    """
    allowed = set()
    if not state.get("order_loaded"):
        allowed.add("order_agent")
    if state.get("order_loaded") and not state.get("fraud_checked"):
        allowed.add("fraud_agent")
    if state.get("eligible") is False:
        allowed.add("finish")
    if state.get("eligible") and (not state.get("return_id") or not state.get("pickup_id")):
        allowed.add("returns_agent")
    if state.get("return_id") and state.get("pickup_id") and not state.get("refund_status"):
        allowed.add("refund_agent")
    if state.get("refund_status"):
        allowed.add("finish")
    return allowed


def _rule_based_route(state):
    if not state.get("order_loaded"):
        return "order_agent"
    if not state.get("fraud_checked"):
        return "fraud_agent"
    if state.get("eligible") is False:
        return "finish"
    if not state.get("return_id") or not state.get("pickup_id"):
        return "returns_agent"
    if not state.get("refund_status"):
        return "refund_agent"
    return "finish"


def _llm_route(state):
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=config.get_openrouter_model(),
        base_url="https://openrouter.ai/api/v1",
        api_key=config.get_openrouter_api_key(),
        temperature=0,
    )
    prompt = (
        "You are a supervisor routing a customer refund request to one specialized agent. "
        "Reply with exactly one word: order_agent, fraud_agent, returns_agent, refund_agent, or finish.\n"
        f"State: order_loaded={state.get('order_loaded')}, fraud_checked={state.get('fraud_checked')}, "
        f"eligible={state.get('eligible')}, return_id={state.get('return_id')}, "
        f"pickup_id={state.get('pickup_id')}, refund_status={state.get('refund_status')}"
    )
    choice = llm.invoke(prompt).content.strip().lower()
    valid = {"order_agent", "fraud_agent", "returns_agent", "refund_agent", "finish"}
    if choice not in valid:
        return _rule_based_route(state)

    allowed = _allowed_agents(state)
    if choice not in allowed:
        logging_config.log_event(
            logger,
            "supervisor.llm_choice_rejected",
            choice=choice,
            allowed=sorted(allowed),
        )
        return _rule_based_route(state)
    return choice


def supervisor(state):
    if config.get_openrouter_api_key_optional():
        try:
            next_agent = _llm_route(state)
        except Exception as exc:
            logging_config.log_event(logger, "supervisor.llm_failed", error=str(exc))
            next_agent = _rule_based_route(state)
    else:
        next_agent = _rule_based_route(state)

    logging_config.log_event(logger, "supervisor.route", next_agent=next_agent)
    return {
        "next_agent": next_agent,
        "agent_trace": list(state.get("agent_trace") or []) + [f"supervisor->{next_agent}"],
    }


def route(state):
    return state.get("next_agent", "finish")


def build_supervisor_graph():
    db.init_business_db()

    builder = StateGraph(agents.RefundState)
    builder.add_node("supervisor", supervisor)
    builder.add_node("order_agent", agents.build_order_agent())
    builder.add_node("fraud_agent", agents.build_fraud_agent())
    builder.add_node("returns_agent", agents.build_returns_agent())
    builder.add_node("refund_agent", agents.build_refund_agent())

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        route,
        {
            "order_agent": "order_agent",
            "fraud_agent": "fraud_agent",
            "returns_agent": "returns_agent",
            "refund_agent": "refund_agent",
            "finish": END,
        },
    )
    for name in ("order_agent", "fraud_agent", "returns_agent", "refund_agent"):
        builder.add_edge(name, "supervisor")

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
