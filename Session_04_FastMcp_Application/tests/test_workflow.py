"""Exercise FastAPI -> actual in-memory MCP client/server -> mocked OpenRouter."""
import asyncio
import json

from fastapi.testclient import TestClient
from fastmcp import Client
import httpx
import pytest

from content_mcp import server
from content_mcp.generation import ContentGenerator
from content_mcp.openrouter import OpenRouterClient
from web_app.gateway import MCPGateway
from web_app.main import create_app


@pytest.fixture
def web(monkeypatch):
    def handler(request):
        prompt = json.loads(request.content)["messages"][0]["content"]
        if "exactly ten" in prompt:
            content = json.dumps({"questions": [{"question": f"Concept {i}?", "answer": f"Explanation {i}."} for i in range(1, 11)]})
        else:
            content = "# A useful title\n\nAn **educational** explanation.\n\n- Practical example"
        return httpx.Response(200, json={"model": "test/model", "choices": [{"finish_reason": "stop", "message": {"content": content}}]})
    generator = ContentGenerator(OpenRouterClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(server, "generator", generator)
    app = create_app(MCPGateway(client_factory=lambda: Client(server.mcp)))
    with TestClient(app) as client:
        yield client


def test_discovery_without_model_request(web, monkeypatch):
    async def unexpected(*args, **kwargs):
        raise AssertionError("Discovery must not invoke the model")
    monkeypatch.setattr(server.generator, "generate", unexpected)
    response = web.get("/api/tools")
    assert response.status_code == 200
    tools = response.json()["tools"]
    assert {item["name"] for item in tools} == {"generate_article", "generate_newsletter", "generate_top10_qa"}
    assert all("title" in item["input_schema"]["properties"] for item in tools)


@pytest.mark.parametrize("kind", ["article", "newsletter", "qa"])
def test_generation_through_mcp(web, kind):
    response = web.post(f"/api/generate/{kind}", json={"title": "  Database indexing  "})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["kind"] == kind and result["title"] == "Database indexing"
    if kind == "qa":
        assert len(result["questions"]) == 10


def test_learning_pack(web):
    response = web.post("/api/learning-pack", json={"title": "Database indexing"})
    assert response.status_code == 200, response.text
    assert set(response.json()["items"]) == {"article", "newsletter", "qa"}


def test_formatted_article_and_safe_render(web):
    response = web.get("/generate-article/Database%20indexing")
    assert response.status_code == 200
    assert "<h1>A useful title</h1>" in response.text
    assert "<strong>educational</strong>" in response.text
    html = web.post("/render", json={"content": '<script>alert(1)</script><img src=x onerror=alert(1)>[click](javascript:alert(1))\n\n**Bold**'}).text
    assert "<script" not in html and "<img" not in html and 'href="javascript:' not in html
    assert "<strong>Bold</strong>" in html


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_invalid_title_is_rejected(web, title):
    assert web.post("/api/generate/article", json={"title": title}).status_code == 422


def test_provider_429_survives_mcp_boundary(web, monkeypatch):
    from content_mcp.errors import GenerationError
    async def limited(*args, **kwargs):
        raise GenerationError("openrouter_error", "OpenRouter HTTP 429: Provider shared capacity exhausted", 429, "30")
    monkeypatch.setattr(server.generator, "generate", limited)
    response = web.post("/api/generate/article", json={"title": "Indexes"})
    assert response.status_code == 503, response.text
    assert response.json()["detail"]["upstream_status"] == 429
    assert "shared capacity" in response.json()["detail"]["message"]


def test_bad_qa_is_reported(web, monkeypatch):
    async def malformed(*args, **kwargs):
        return {"content": '{"questions": []}', "model": "test/model", "usage": {}}
    monkeypatch.setattr(server.generator.provider, "complete", malformed)
    response = web.post("/api/generate/qa", json={"title": "Indexes"})
    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "invalid_qa_response"


def test_unavailable_mcp_server_has_actionable_error():
    class Unavailable:
        async def __aenter__(self):
            raise ConnectionError("Connection refused")
        async def __aexit__(self, *args):
            pass
    app = create_app(MCPGateway(client_factory=Unavailable))
    with TestClient(app) as client:
        response = client.get("/api/tools")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "mcp_unavailable"


def test_web_page_and_openapi(web):
    assert web.get("/").status_code == 200
    assert web.get("/static/style.css").status_code == 200
    paths = web.get("/openapi.json").json()["paths"]
    assert "/api/generate/{kind}" in paths
    assert "/api/tools" in paths
