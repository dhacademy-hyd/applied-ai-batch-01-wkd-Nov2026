"""Agent loop with durable session state.

The conversation history is persisted to checkpoints.db after every step, so a
restart can resume from the last completed tool call instead of starting over.
"""

import json
import logging
import os

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
    messages_from_dict,
    messages_to_dict,
)
from langchain_openai import ChatOpenAI

import config
import db
import logging_config
import tools

logging_config.configure_logging()
logger = logging.getLogger("stage5.agent")

SYSTEM_PROMPT = (
    "You are a customer support agent for an electronics store. "
    "Use the available tools to investigate and act on the customer's request. "
    "Refunds above \u20b950,000 require manager approval. "
    "Complete the full return and refund process, including scheduling a pickup "
    "and requesting manager approval when required. "
    "If a tool reports that approval is pending, tell the customer the request is "
    "awaiting manager approval and stop."
)


def build_llm():
    return ChatOpenAI(
        model=config.get_openrouter_model(),
        base_url="https://openrouter.ai/api/v1",
        api_key=config.get_openrouter_api_key(),
    ).bind_tools(tools.ALL_TOOLS)


def _load_messages(session_id):
    row = db.get_session(session_id)
    if not row:
        return None
    return messages_from_dict(json.loads(row["messages"]))


def _save_messages(session_id, messages, status):
    db.save_session(session_id, json.dumps(messages_to_dict(messages)), status)


def run_session(session_id, user_message):
    """Run (or resume) the agent for a session."""
    llm = build_llm()
    tool_map = {t.name: t for t in tools.ALL_TOOLS}

    messages = _load_messages(session_id)
    if messages is None:
        messages = [SystemMessage(content=SYSTEM_PROMPT)]
        db.create_session(session_id, json.dumps(messages_to_dict(messages)))

    messages.append(HumanMessage(content=user_message))
    _save_messages(session_id, messages, "RUNNING")

    while True:
        response = llm.invoke(messages)
        messages.append(response)
        _save_messages(session_id, messages, "RUNNING")

        if not response.tool_calls:
            _save_messages(session_id, messages, "COMPLETED")
            logging_config.log_event(logger, "session.completed", session_id=session_id)
            return {"session_id": session_id, "status": "COMPLETED", "reply": response.content}

        for call in response.tool_calls:
            name = call["name"]
            logging_config.log_event(
                logger, "tool.call", session_id=session_id, tool=name, args=call["args"]
            )
            if name not in tool_map:
                result = ToolMessage(
                    content=f"Unknown tool: {name}", tool_call_id=call["id"]
                )
            else:
                try:
                    result = ToolMessage(
                        content=str(tool_map[name].invoke(call["args"])),
                        tool_call_id=call["id"],
                    )
                except Exception as exc:
                    messages.append(
                        ToolMessage(content=f"Tool {name} failed: {exc}", tool_call_id=call["id"])
                    )
                    _save_messages(session_id, messages, "FAILED")
                    logging_config.log_event(
                        logger, "tool.failed", session_id=session_id, tool=name, error=str(exc)
                    )
                    raise

            messages.append(result)
            _save_messages(session_id, messages, "RUNNING")
