import json

import httpx
import pytest

from app.providers import JevClassifier, OpenRouterGenerator
from app.workflows import provider_call

MESSAGES = [{"role": "user", "content": "Synthetic customer ticket"}]


def choice(value):
    return {"type": "choice", "choice": value, "confidence": 0.9, "probabilities": {value: 1.0}}


@pytest.mark.parametrize("model", ["~typesafe/jev-latest", "jev-latest"])
async def test_jev_openrouter_documented_wire_contract(model):
    async def handler(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/systemone"
        assert request.headers["authorization"] == "Bearer fake-openrouter"
        body = json.loads(request.content)
        assert body["model"] == model
        assert body["state"] == {"customer_ticket": "Synthetic lockout ticket"}
        assert set(body["questions"]) == {"category", "priority"}
        assert set(body["questions"]["category"]["criteria"]) == {
            "login",
            "software_install",
            "other",
        }
        assert set(body["questions"]["priority"]["criteria"]) == {"low", "normal", "high"}
        return httpx.Response(
            200,
            json={
                "answers": {"category": choice("login"), "priority": choice("high")},
                "model": "jev-latest",
                "usage": {"input_tokens": 100, "output_tokens": 20},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await JevClassifier(client, "fake-openrouter", model).classify(
            "Synthetic lockout ticket"
        )
    assert result.category == "login" and result.priority == "high"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"answers": {}},
        {"answers": {"category": choice("unknown"), "priority": choice("high")}},
        {"answers": {"category": {**choice("login"), "type": "noul"}, "priority": choice("high")}},
    ],
)
async def test_jev_malformed_response_maps_to_502(payload):
    from app.errors import ProviderFailure

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as client:
        with pytest.raises(ProviderFailure) as error:
            await provider_call(JevClassifier(client, "fake", "jev-latest").classify("test"), 1)
        assert error.value.status_code == 502


async def test_openrouter_complete_wire_contract():
    def handler(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer fake-or"
        body = json.loads(request.content)
        assert body["model"] == "account/model" and body["messages"] == MESSAGES
        assert body["stream"] is False
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "A draft."}, "finish_reason": "stop"}]}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert (
            await OpenRouterGenerator(client, "fake-or", "account/model").generate(MESSAGES)
            == "A draft."
        )


@pytest.mark.parametrize(
    "payload",
    [
        {"error": {"message": "secret"}},
        {"choices": []},
        {"choices": [{"message": {"content": "partial"}, "finish_reason": "length"}]},
        {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]},
        {
            "choices": [
                {
                    "message": {"content": "partial"},
                    "finish_reason": "stop",
                    "error": {"message": "secret"},
                }
            ]
        },
    ],
)
async def test_openrouter_bad_complete_response(payload):
    from app.errors import ProviderFailure

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as client:
        with pytest.raises(ProviderFailure):
            await provider_call(OpenRouterGenerator(client, "fake", "model").generate(MESSAGES), 1)


class ByteStream(httpx.AsyncByteStream):
    def __init__(self, content):
        self.content, self.closed = content.encode(), False

    async def __aiter__(self):
        # Deliberately split inside SSE lines and multibyte UTF-8 characters.
        for offset in range(0, len(self.content), 7):
            yield self.content[offset : offset + 7]

    async def aclose(self):
        self.closed = True


def frame(payload):
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\r\n\r\n"


def delta(content, finish=None):
    return {"choices": [{"index": 0, "delta": {"content": content}, "finish_reason": finish}]}


async def test_openrouter_real_chunk_parser_and_socket_close():
    stream = ByteStream(
        ": OPENROUTER PROCESSING\r\n\r\n"
        + frame(delta(None))
        + frame(delta("Hello "))
        + frame(delta("café"))
        + frame(delta(None, "stop"))
        + frame({"choices": [], "usage": {}})
        + "data: [DONE]\r\n\r\n"
    )

    def handler(request):
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        chunks = [
            text async for text in OpenRouterGenerator(client, "fake", "model").stream(MESSAGES)
        ]
    assert chunks == ["Hello ", "café"]
    assert stream.closed


@pytest.mark.parametrize(
    "tail",
    [
        frame({"error": {"message": "secret"}}),
        "data: not-json\n\n",
        frame(delta(None, "error")),
        frame(delta(None, "length")),
        "",  # EOF without completion is a failure.
        "data: [DONE]\n\n",  # Sentinel without stop finish reason.
        'data: {"choices": []}',  # Incomplete SSE frame.
    ],
)
async def test_stream_errors_and_truncated_streams(tail):
    from app.errors import ProviderFailure

    stream = ByteStream(frame(delta("partial")) + tail)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200, headers={"Content-Type": "text/event-stream"}, stream=stream
            )
        )
    ) as client:
        generator = OpenRouterGenerator(client, "fake", "model").stream(MESSAGES)
        assert await anext(generator) == "partial"
        with pytest.raises(ProviderFailure):
            await provider_call(anext(generator), 1)
    assert stream.closed


async def test_adapter_closes_socket_on_consumer_disconnect():
    stream = ByteStream(
        frame(delta("one")) + frame(delta("two")) + frame(delta(None, "stop")) + "data: [DONE]\n\n"
    )
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200, headers={"Content-Type": "text/event-stream"}, stream=stream
            )
        )
    ) as client:
        generator = OpenRouterGenerator(client, "fake", "model").stream(MESSAGES)
        assert await anext(generator) == "one"
        await generator.aclose()
        assert stream.closed


@pytest.mark.parametrize(
    "status,expected", [(401, 502), (429, 502), (500, 502), (408, 504), (504, 504)]
)
@pytest.mark.parametrize("provider", ["jev", "reply", "stream"])
async def test_upstream_status_mapping(status, expected, provider):
    from app.errors import ProviderFailure

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(status, json={"error": "secret"}))
    ) as client:
        generator = OpenRouterGenerator(client, "fake", "model")
        operation = (
            JevClassifier(client, "fake", "jev-latest").classify("test")
            if provider == "jev"
            else generator.generate(MESSAGES)
            if provider == "reply"
            else anext(generator.stream(MESSAGES))
        )
        with pytest.raises(ProviderFailure) as error:
            await provider_call(operation, 1)
        assert error.value.status_code == expected
