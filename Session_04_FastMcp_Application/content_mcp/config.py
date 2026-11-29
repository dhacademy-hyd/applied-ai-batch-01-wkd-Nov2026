"""Load configuration relative to this project, regardless of the current folder."""
from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    max_tokens: int
    provider_timeout: float
    mcp_host: str
    mcp_port: int
    mcp_url: str
    tool_timeout: float

    @classmethod
    def load(cls):
        settings = cls(
            api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
            model=os.getenv("OPENROUTER_MODEL", "").strip(),
            max_tokens=int(os.getenv("OPENROUTER_MAX_TOKENS", "3000")),
            provider_timeout=float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "90")),
            mcp_host=os.getenv("MCP_SERVER_HOST", "127.0.0.1"),
            mcp_port=int(os.getenv("MCP_SERVER_PORT", "8001")),
            mcp_url=os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001/mcp"),
            tool_timeout=float(os.getenv("MCP_TOOL_TIMEOUT_SECONDS", "120")),
        )
        if min(settings.max_tokens, settings.provider_timeout, settings.tool_timeout) <= 0:
            raise ValueError("Token and timeout settings must be positive numbers.")
        if not 1 <= settings.mcp_port <= 65535:
            raise ValueError("MCP_SERVER_PORT must be between 1 and 65535.")
        return settings

