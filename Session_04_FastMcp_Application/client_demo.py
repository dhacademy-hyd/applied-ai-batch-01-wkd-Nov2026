"""A second consumer of the MCP server, independent of FastAPI."""
import argparse
import asyncio
import json

from fastmcp import Client
from fastmcp.exceptions import ToolError

from content_mcp.config import Settings
from content_mcp.models import TOOL_NAMES


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=list(TOOL_NAMES))
    parser.add_argument("--title")
    args = parser.parse_args()
    if bool(args.kind) != bool(args.title):
        parser.error("Provide both --kind and --title, or neither to list tools only.")
    settings = Settings.load()
    try:
        async with Client(settings.mcp_url) as client:
            print("Tools discovered from the MCP server:")
            for tool in await client.list_tools():
                print(f"\n{tool.name}: {tool.description}")
                print(json.dumps(tool.input_schema, indent=2))
            if args.kind:
                result = await client.call_tool(TOOL_NAMES[args.kind], {"title": args.title}, timeout=settings.tool_timeout)
                # structured_content is plain JSON. result.data can contain SDK dataclasses.
                value = result.structured_content
                print("\nGenerated result:")
                print(json.dumps(value, indent=2, ensure_ascii=False))
    except ToolError as exc:
        parser.exit(1, f"Tool failed: {exc}\n")
    except Exception as exc:
        parser.exit(1, f"MCP request failed ({type(exc).__name__}): {exc}\nCheck the MCP server terminal and MCP_SERVER_URL.\n")


if __name__ == "__main__":
    asyncio.run(main())
