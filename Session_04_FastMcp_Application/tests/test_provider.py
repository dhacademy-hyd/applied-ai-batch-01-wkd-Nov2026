import asyncio
from dataclasses import replace

import httpx
import pytest

from content_mcp.config import Settings
from content_mcp.errors import GenerationError
from content_mcp.openrouter import OpenRouterClient


def call(handler, settings=None):
    provider = OpenRouterClient(settings or Settings.load(), transport=httpx.MockTransport(handler))
    return asyncio.run(provider.complete("Write educational content", "Database indexing"))


def test_provider_success():
    result = call(lambda request: httpx.Response(200, json={"model": "test/model", "choices": [{"finish_reason": "stop", "message": {"content": "# Indexes\n\nAn index speeds up selected reads."}}], "usage": {"total_tokens": 20}}))
    assert result["content"].startswith("# Indexes")
    assert result["usage"]["total_tokens"] == 20


@pytest.mark.parametrize("status", [400, 401, 402, 429, 500, 503])
def test_provider_http_error_preserves_explanation(status):
    def handler(request):
        return httpx.Response(status, headers={"Retry-After": "30"}, json={"error": {"message": "Provider returned error", "metadata": {"raw": "The shared endpoint is temporarily rate limited."}}})
    with pytest.raises(GenerationError) as error:
        call(handler)
    assert error.value.payload["upstream_status"] == status
    assert "shared endpoint" in str(error.value)
    assert error.value.payload["retry_after"] == "30"


def test_embedded_error_in_success_response():
    with pytest.raises(GenerationError) as error:
        call(lambda request: httpx.Response(200, json={"error": {"code": 429, "message": "Capacity exceeded"}}))
    assert error.value.payload["upstream_status"] == 429


def test_secret_redaction():
    with pytest.raises(GenerationError) as error:
        call(lambda request: httpx.Response(401, json={"error": {"message": "Rejected test-key-not-a-real-secret"}}))
    assert "test-key-not-a-real-secret" not in str(error.value)
    assert "[redacted]" in str(error.value)


@pytest.mark.parametrize("body,code", [
    ({"choices": []}, "invalid_provider_response"),
    ({"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]}, "output_truncated"),
    ({"choices": [{"finish_reason": "content_filter", "message": {"content": ""}}]}, "generation_stopped"),
    ({"choices": [{"finish_reason": "stop", "message": {"content": " "}}]}, "empty_model_response"),
])
def test_invalid_model_responses(body, code):
    with pytest.raises(GenerationError) as error:
        call(lambda request: httpx.Response(200, json=body))
    assert error.value.payload["code"] == code


def test_provider_timeout():
    def handler(request):
        raise httpx.ReadTimeout("timed out", request=request)
    with pytest.raises(GenerationError) as error:
        call(handler)
    assert error.value.payload["code"] == "provider_timeout"


def test_missing_configuration_does_not_call_provider():
    def unexpected(request):
        raise AssertionError("No HTTP request expected")
    with pytest.raises(GenerationError) as error:
        call(unexpected, replace(Settings.load(), api_key=""))
    assert error.value.payload["code"] == "configuration_error"

