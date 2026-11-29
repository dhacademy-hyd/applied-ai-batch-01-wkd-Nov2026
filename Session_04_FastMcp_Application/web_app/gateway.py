"""Translate between FastAPI's REST responses and the MCP tool protocol."""
import json
import logging

from fastapi import HTTPException
from fastmcp import Client
from fastmcp.exceptions import ToolError

from content_mcp.config import Settings
from content_mcp.models import TOOL_NAMES

logger = logging.getLogger(__name__)


class MCPGateway:
    def __init__(self, client_factory=None):
        settings = Settings.load()
        self.timeout = settings.tool_timeout
        self.client_factory = client_factory or (lambda: Client(settings.mcp_url))

    @staticmethod
    def translate_error(exc: ToolError) -> HTTPException:
        try:
            detail = json.loads(str(exc))
            if not isinstance(detail, dict) or not isinstance(detail.get("message"), str):
                raise ValueError
        except ValueError:
            detail = {"code": "mcp_tool_error", "message": str(exc)[:1500]}
        code = detail.get("code")
        status = 502
        if code == "invalid_input":
            status = 422
        elif code == "provider_timeout":
            status = 504
        elif code in {"configuration_error", "provider_connection_error"} or detail.get("upstream_status") in {429, 503}:
            status = 503
        return HTTPException(status_code=status, detail=detail)

    async def execute(self, operation):
        try:
            async with self.client_factory() as client:
                return await operation(client)
        except ToolError as exc:
            raise self.translate_error(exc) from exc
        except HTTPException:
            raise
        except (TimeoutError, ConnectionError, OSError) as exc:
            raise HTTPException(status_code=503, detail={"code": "mcp_unavailable", "message": "Could not reach the MCP server, or its response timed out. Start it in Terminal 1 and check MCP_SERVER_URL and MCP_TOOL_TIMEOUT_SECONDS."}) from exc
        except Exception as exc:
            # Transport libraries may wrap failures in an exception group.
            logger.exception("MCP operation failed")
            raise HTTPException(status_code=503, detail={"code": "mcp_connection_error", "message": "MCP discovery or communication failed. Check the MCP server terminal and configuration."}) from exc

    async def list_tools(self):
        async def operation(client):
            tools = await client.list_tools()
            return [{"name": tool.name, "description": tool.description,
                     "input_schema": tool.input_schema} for tool in tools]
        return await self.execute(operation)

    async def generate(self, kind: str, title: str):
        async def operation(client):
            result = await client.call_tool(TOOL_NAMES[kind], {"title": title}, timeout=self.timeout)
            return result.data
        return await self.execute(operation)

    async def learning_pack(self, title: str):
        async def operation(client):
            items = {}
            # Three explicit calls, one connection. No agent or extra routing LLM.
            for kind, tool_name in TOOL_NAMES.items():
                result = await client.call_tool(tool_name, {"title": title}, timeout=self.timeout)
                items[kind] = result.data
            return {"title": title, "items": items}
        return await self.execute(operation)

