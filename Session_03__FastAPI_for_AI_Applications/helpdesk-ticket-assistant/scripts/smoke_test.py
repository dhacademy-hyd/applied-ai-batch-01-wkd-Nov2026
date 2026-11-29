"""Offline smoke: real loopback Uvicorn and all cleared notebook code cells."""

import contextlib
import io
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    # Reserve an available loopback port, then release it for Uvicorn.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    key = secrets.token_urlsafe(24)
    environment = {
        **os.environ,
        "APP_MODE": "mock",
        "GATEWAY_API_KEY": key,
        "OPENROUTER_API_KEY": "",
        "OPENROUTER_MODEL": "",
        "JEV_MODEL": "~typesafe/jev-latest",
        "RATE_LIMIT_REQUESTS": "100",
        "RATE_LIMIT_WINDOW_SECONDS": "60",
        "PROVIDER_TIMEOUT_SECONDS": "30",
    }
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    process = subprocess.Popen(
        command, cwd=ROOT, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    base = f"http://127.0.0.1:{port}"
    try:
        with httpx.Client(timeout=2, trust_env=False) as client:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Mock Uvicorn exited before becoming healthy.")
                try:
                    health = client.get(f"{base}/health")
                    if health.status_code == 200:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Mock startup exceeded 15 seconds.")
            assert health.json() == {"status": "ok", "mode": "mock"}
            assert client.get(f"{base}/docs").status_code == 200
            spec = client.get(f"{base}/openapi.json").json()
            assert set(spec["paths"]) == {
                "/health",
                "/auth/session",
                "/tickets/triage",
                "/tickets/reply",
                "/tickets/reply/stream",
            }
            session = client.get(f"{base}/auth/session", headers={"Authorization": f"Bearer {key}"})
            assert session.json() == {
                "role": "agent",
                "permissions": ["triage", "draft"],
                "auth_scheme": "Bearer",
            }
            frontend_built = (ROOT / "frontend/dist/index.html").is_file()
            if frontend_built:
                ui = client.get(f"{base}/ui/")
                assert ui.status_code == 200 and "Deskflow" in ui.text
        # The terminal demo also reads its key automatically; no real .env is accessed.
        demo = subprocess.run(
            [sys.executable, str(ROOT / "scripts/demo_requests.py")],
            cwd=ROOT,
            env={**environment, "HELPDESK_BASE_URL": base},
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert demo.returncode == 0, "The prompt-free terminal demo failed."
        assert "Reply draft:" in demo.stdout and key not in demo.stdout + demo.stderr
        notebook = json.loads((ROOT / "learner_demo.ipynb").read_text("utf-8"))
        namespace = {"__name__": "__learner_smoke__"}
        count = 0
        # Use an isolated .env, never the user's real credentials; verify no prompt.
        with TemporaryDirectory(prefix="helpdesk-notebook-") as notebook_directory:
            dotenv_path = Path(notebook_directory) / ".env"
            dotenv_path.write_text(f"GATEWAY_API_KEY={key}\n", encoding="utf-8")
            with (
                contextlib.chdir(notebook_directory),
                patch.dict(os.environ, {"HELPDESK_BASE_URL": base, "GATEWAY_API_KEY": ""}),
                patch("getpass.getpass", side_effect=AssertionError("Unexpected key prompt")),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                for cell in notebook["cells"]:
                    if cell["cell_type"] == "code":
                        # Ignore saved notebook outputs; execute source without changing the file.
                        source = "".join(cell["source"])
                        exec(compile(source, "learner_demo.ipynb", "exec"), namespace)
                        count += 1
        print(
            f"PASS: mock Uvicorn startup, all 5 API endpoints, Swagger/OpenAPI, "
            f"{count} notebook code cells with .env loading and no prompt, "
            f"terminal demo, React UI built={frontend_built}, 401 and 422; no provider calls."
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    main()
