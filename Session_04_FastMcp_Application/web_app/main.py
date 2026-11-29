"""Run with: python -m uvicorn web_app.main:app --reload --port 8000"""
from pathlib import Path
from typing import Literal

import bleach
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import markdown
from pydantic import BaseModel, Field

from content_mcp.models import GeneratedContent, GenerationRequest, Title
from web_app.gateway import MCPGateway

HERE = Path(__file__).resolve().parent


class RenderRequest(BaseModel):
    content: str = Field(max_length=100000)


def render_markdown(text: str) -> str:
    html = markdown.markdown(text, extensions=["fenced_code", "tables"])
    return bleach.clean(
        html,
        tags=["p", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "ul", "ol", "li", "blockquote", "pre", "code", "a", "br", "hr", "table", "thead", "tbody", "tr", "th", "td"],
        attributes={"a": ["href", "title"]}, protocols=["http", "https", "mailto"], strip=True,
    )


def create_app(gateway: MCPGateway | None = None) -> FastAPI:
    app = FastAPI(title="Content Generation Workshop", version="1.0.0",
                  description="FastAPI consumes three FastMCP tools; only the MCP server calls OpenRouter.")
    app.state.gateway = gateway or MCPGateway()
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.filters["article_html"] = render_markdown

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def home(request: Request):
        return templates.TemplateResponse(request=request, name="index.html")

    @app.get("/health")
    async def health():
        """Checks this web process only. Use /api/tools to check the MCP connection."""
        return {"status": "ok", "service": "fastapi-client"}

    @app.post("/render", response_class=HTMLResponse, include_in_schema=False)
    async def render(body: RenderRequest):
        """Format text for the browser without making another model call."""
        return HTMLResponse(render_markdown(body.content))

    @app.get("/api/tools")
    async def tools():
        """Discover tool names, descriptions, and input schemas without an LLM call."""
        return {"tools": await app.state.gateway.list_tools()}

    @app.post("/api/generate/{kind}", response_model=GeneratedContent)
    async def generate(kind: Literal["article", "newsletter", "qa"], body: GenerationRequest):
        """Select an MCP tool explicitly and return its structured result."""
        return await app.state.gateway.generate(kind, body.title)

    @app.post("/api/learning-pack")
    async def learning_pack(body: GenerationRequest):
        """Call all three tools sequentially. Each tool makes one model request."""
        return await app.state.gateway.learning_pack(body.title)

    @app.get("/generate-article/{title}", response_class=HTMLResponse)
    async def article_page(request: Request, title: Title):
        """A familiar path-style URL, now backed by an MCP tool and rendered as HTML."""
        result = await app.state.gateway.generate("article", title)
        return templates.TemplateResponse(request=request, name="article.html", context={"article": result})

    return app


app = create_app()

