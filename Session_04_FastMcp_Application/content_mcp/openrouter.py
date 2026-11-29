"""The only module that knows how to call OpenRouter. No MCP or FastAPI logic here."""
from http import HTTPStatus
import json

import httpx

from content_mcp.config import Settings
from content_mcp.errors import GenerationError


class OpenRouterClient:
    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, settings: Settings | None = None, transport=None):
        self.settings = settings or Settings.load()
        self.transport = transport  # Tests inject httpx.MockTransport, never real credentials.

    def safe_message(self, value: str) -> str:
        """Expose the provider's explanation, while redacting the configured key."""
        if self.settings.api_key:
            value = value.replace(self.settings.api_key, "[redacted]")
        return value[:1500]

    def provider_error(self, status: int, body: dict, retry_after=None):
        error = body.get("error", {})
        if not isinstance(error, dict):
            error = {"message": str(error)}
        message = str(error.get("message") or "Provider returned no further explanation.")
        metadata = error.get("metadata")
        if isinstance(metadata, dict):
            raw = metadata.get("raw")
            # Some providers explain shared-capacity limits only in metadata.raw.
            if isinstance(raw, str) and raw.strip() and raw not in message:
                message += " " + raw
        phrase = HTTPStatus(status).phrase if status in HTTPStatus._value2member_map_ else "Provider error"
        return GenerationError(
            "openrouter_error", self.safe_message(f"OpenRouter HTTP {status} ({phrase}): {message}"),
            upstream_status=status, retry_after=retry_after,
        )

    async def complete(self, system: str, title: str) -> dict:
        if not self.settings.api_key or not self.settings.model:
            raise GenerationError(
                "configuration_error",
                "Set OPENROUTER_API_KEY and OPENROUTER_MODEL in the project's .env file, then restart the MCP server.",
            )
        body = {
            "model": self.settings.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps({"topic": title}, ensure_ascii=False)},
            ],
            "temperature": 0.3,
            "max_tokens": self.settings.max_tokens,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.provider_timeout, transport=self.transport,
            ) as client:
                response = await client.post(
                    self.URL, json=body,
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                )
        except httpx.TimeoutException as exc:
            raise GenerationError("provider_timeout", "OpenRouter timed out. Try again or increase OPENROUTER_TIMEOUT_SECONDS.") from exc
        except httpx.RequestError as exc:
            raise GenerationError("provider_connection_error", "Could not connect to OpenRouter. Check internet access, DNS, proxy settings, and firewall rules.") from exc

        try:
            data = response.json()
        except ValueError as exc:
            if response.is_error:
                raise self.provider_error(response.status_code, {}, response.headers.get("Retry-After")) from exc
            raise GenerationError("invalid_provider_response", "OpenRouter returned a response that was not valid JSON.") from exc
        if not isinstance(data, dict):
            raise GenerationError("invalid_provider_response", "OpenRouter returned an unexpected JSON structure.")
        if response.is_error or data.get("error"):
            embedded = data.get("error", {})
            code = embedded.get("code") if isinstance(embedded, dict) else None
            status = response.status_code if response.is_error else (code if isinstance(code, int) and 400 <= code <= 599 else 502)
            raise self.provider_error(status, data, response.headers.get("Retry-After"))

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise GenerationError("invalid_provider_response", "OpenRouter returned no completion choices.")
        choice = choices[0]
        reason = choice.get("finish_reason")
        if reason == "length":
            raise GenerationError("output_truncated", "The model reached the output token limit. Increase OPENROUTER_MAX_TOKENS or request a shorter response.")
        if reason in {"content_filter", "error"}:
            raise GenerationError("generation_stopped", f"The provider stopped generation with finish_reason={reason}.")
        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise GenerationError("empty_model_response", "The model returned no text. Select a text/chat model or adjust its output budget.")
        return {
            "content": content.strip(),
            "model": str(data.get("model") or self.settings.model),
            "usage": data.get("usage") if isinstance(data.get("usage"), dict) else {},
        }

