"""Optional real-localhost smoke check. Run: python -m tests.http_smoke

No real provider requests are made. This script owns and stops its temporary servers.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

os.environ["OPENROUTER_API_KEY"] = "test-key-not-a-real-secret"
os.environ["OPENROUTER_MODEL"] = "test/model"

import httpx
import uvicorn

from content_mcp import server
from content_mcp.generation import ContentGenerator
from content_mcp.openrouter import OpenRouterClient
from web_app.gateway import MCPGateway
from web_app.main import create_app


def start(app):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    service = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
    thread = threading.Thread(target=service.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not service.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            service.should_exit = True
            thread.join(timeout=3)
            sock.close()
            raise RuntimeError("Temporary HTTP server did not start")
        time.sleep(.05)
    return service, thread, sock, port


def main():
    calls = []
    state = {"limited": False}
    def provider(request):
        calls.append(request)
        if state["limited"]:
            return httpx.Response(429, headers={"Retry-After": "30"}, json={"error": {"message": "Shared provider capacity exhausted"}})
        prompt = json.loads(request.content)["messages"][0]["content"]
        content = json.dumps({"questions": [{"question": f"Question {i}?", "answer": f"Answer {i}."} for i in range(1, 11)]}) if "exactly ten" in prompt else "# Database indexing\n\nA **formatted** explanation."
        return httpx.Response(200, json={"model": "test/model", "choices": [{"finish_reason": "stop", "message": {"content": content}}]})
    server.generator = ContentGenerator(OpenRouterClient(transport=httpx.MockTransport(provider)))
    services = []
    try:
        mcp_service = start(server.mcp.http_app())
        services.append(mcp_service)
        os.environ["MCP_SERVER_URL"] = f"http://127.0.0.1:{mcp_service[3]}/mcp"
        api_service = start(create_app(MCPGateway()))
        services.append(api_service)
        with httpx.Client(base_url=f"http://127.0.0.1:{api_service[3]}", timeout=30, trust_env=False) as web:
            response = web.get("/api/tools")
            assert response.status_code == 200, response.text
            assert len(response.json()["tools"]) == 3 and len(calls) == 0
            print("PASS: real HTTP discovery exposes three tools without a model request.")
            for kind in ["article", "newsletter", "qa"]:
                response = web.post(f"/api/generate/{kind}", json={"title": "Database indexing strategy"})
                assert response.status_code == 200, response.text
                assert response.json()["kind"] == kind
            print("PASS: all three FastAPI operations call FastMCP over real HTTP.")
            response = web.post("/api/learning-pack", json={"title": "Database indexing strategy"})
            assert response.status_code == 200, response.text
            assert set(response.json()["items"]) == {"article", "newsletter", "qa"}
            response = web.get("/generate-article/database%20indexing%20strategy")
            assert response.status_code == 200 and "<strong>formatted</strong>" in response.text
            print("PASS: learning pack and formatted article URL work across the HTTP boundary.")
            response = web.get("/")
            assert response.status_code == 200
            response = web.post("/render", json={"content": "## Heading\n\n**Bold**"})
            assert response.status_code == 200 and "<h2>Heading</h2>" in response.text
            state["limited"] = True
            response = web.post("/api/generate/article", json={"title": "Indexes"})
            assert response.status_code == 503, response.text
            assert response.json()["detail"]["upstream_status"] == 429
            print("PASS: provider HTTP 429 details survive both network layers.")
            state["limited"] = False
        # Stop only FastAPI, then prove the second client does not depend on it.
        api_service[0].should_exit = True
        api_service[1].join(timeout=10)
        root = Path(__file__).resolve().parent.parent
        result = subprocess.run([sys.executable, str(root / "client_demo.py"), "--kind", "newsletter", "--title", "Database indexing strategy"], cwd=root, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stdout + result.stderr
        assert '"kind": "newsletter"' in result.stdout
        print("PASS: independent command-line client generates content with FastAPI stopped.")
        print(f"Verified {len(calls)} mocked provider calls and zero live OpenRouter calls.")
    finally:
        for service, thread, sock, _ in reversed(services):
            service.should_exit = True
            thread.join(timeout=10)
            sock.close()


if __name__ == "__main__":
    main()
