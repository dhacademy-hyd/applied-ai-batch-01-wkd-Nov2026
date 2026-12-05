import asyncio

from langchain_core.exceptions import OutputParserException
from openai import APIConnectionError, APIStatusError, APITimeoutError

MODEL_TIMEOUT_SECONDS = 60
RETRYABLE_OUTPUT_CODES = {"invalid_json", "invalid_schema", "empty_output", "truncated_output"}


class ModelCallError(Exception):
    def __init__(self, code, message, *, upstream_status=None):
        super().__init__(message)
        self.code = code
        self.upstream_status = upstream_status


HTTP_ERRORS = {
    400: ("model_request_rejected", "OpenRouter rejected the request. Check the model's supported parameters and context limit."),
    401: ("authentication_failed", "OpenRouter rejected the API key. Check OPENROUTER_API_KEY."),
    402: ("billing_limit", "Check the OpenRouter credit balance and API key spend limit."),
    403: ("access_denied", "OpenRouter denied access. Check the API key permissions and provider settings."),
    404: ("model_unavailable", "Check the model ID and its provider availability. The evaluator requires an endpoint with JSON Schema support."),
    408: ("upstream_timeout", "OpenRouter or its provider timed out. Retry or choose a faster model for this stage."),
    422: ("model_request_rejected", "OpenRouter could not process the request. Check the model's supported parameters."),
    429: ("rate_limited", "OpenRouter rate-limited the request. Wait briefly or choose another model for this stage."),
    504: ("upstream_timeout", "OpenRouter or its provider timed out. Retry or choose a faster model for this stage."),
}


async def invoke_model(chain, payload):
    try:
        # The SDK timeout applies to network operations. This bounds the whole call.
        async with asyncio.timeout(MODEL_TIMEOUT_SECONDS):
            return await chain.ainvoke(payload)
    except ModelCallError:
        raise
    except (APITimeoutError, TimeoutError):
        raise ModelCallError("model_timeout", f"The model call timed out after up to {MODEL_TIMEOUT_SECONDS} seconds. Retry or choose a faster model for this stage.") from None
    except APIStatusError as exc:
        code, message = HTTP_ERRORS.get(exc.status_code, (
            "provider_error", "OpenRouter or its provider could not complete the request. Retry or choose another model for this stage.",
        ))
        raise ModelCallError(code, message, upstream_status=exc.status_code) from None
    except APIConnectionError:
        raise ModelCallError("connection_failed", "The backend could not reach OpenRouter. Check the connection and retry.") from None
    except OutputParserException:
        raise ModelCallError("invalid_schema", "The response did not match the required output format. Retry or choose another model for this stage.") from None
    except Exception:
        raise ModelCallError("unexpected_model_error", "The model connector or chain failed unexpectedly. Use this request ID to locate the failed stage in the backend log.") from None
