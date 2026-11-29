"""Run with: python -m content_mcp.server"""
import json
import logging

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from content_mcp.config import Settings
from content_mcp.errors import GenerationError
from content_mcp.generation import ContentGenerator
from content_mcp.models import ContentKind, GeneratedContent, Title

mcp = FastMCP("Content Generation Workshop")
generator = ContentGenerator()
logger = logging.getLogger(__name__)


async def run_generation(kind: ContentKind, title: str) -> GeneratedContent:
    logger.info("Executing %s generation tool", kind)
    try:
        return await generator.generate(kind, title)
    except GenerationError as exc:
        # Explicit ToolError messages survive the MCP boundary. Never send the API key.
        raise ToolError(json.dumps(exc.payload)) from exc


@mcp.tool
async def generate_article(title: Title) -> GeneratedContent:
    """Generate an educational Markdown article about the supplied title using OpenRouter."""
    return await run_generation("article", title)


@mcp.tool
async def generate_newsletter(title: Title) -> GeneratedContent:
    """Generate an educational topic newsletter, rather than a live news report, using OpenRouter."""
    return await run_generation("newsletter", title)


@mcp.tool
async def generate_top10_qa(title: Title) -> GeneratedContent:
    """Generate exactly ten distinct questions and answers about the title's concepts using OpenRouter."""
    return await run_generation("qa", title)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings.load()
    mcp.run(transport="http", host=settings.mcp_host, port=settings.mcp_port, path="/mcp")

