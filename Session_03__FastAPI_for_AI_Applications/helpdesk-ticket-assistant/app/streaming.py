"""SSE framing, early failure preflight, and guaranteed upstream cleanup."""

import json
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse

from app.errors import ProviderFailure
from app.schemas import ReplyRequest
from app.workflows import HelpdeskWorkflow, close_stream


def event(name: str, payload: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


class ClosingStreamingResponse(StreamingResponse):
    def __init__(self, content: AsyncIterator[str], upstream: AsyncIterator[str]):
        super().__init__(
            content,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )
        self.upstream = upstream

    async def stream_response(self, send):
        try:
            await super().stream_response(send)
        finally:
            # Cover both receive-side cancellation and ASGI 2.4 send-side OSError,
            # including a disconnect while sending headers before content iteration.
            try:
                await close_stream(self.body_iterator)
            finally:
                await close_stream(self.upstream)


async def reply_event_response(service: HelpdeskWorkflow, body: ReplyRequest) -> StreamingResponse:
    messages, metadata = service.context(body)
    chunks = service.reply_chunks(messages)
    # Prefetch before returning a response: early failures remain HTTP 502/504.
    try:
        first = await anext(chunks)
    except StopAsyncIteration:
        await close_stream(chunks)
        raise ProviderFailure() from None
    except BaseException:
        await close_stream(chunks)
        raise

    async def events():
        try:
            yield event("delta", {"text": first})
            async for chunk in chunks:
                yield event("delta", {"text": chunk})
            yield event("done", metadata)
        except ProviderFailure as exc:
            yield event("error", {"code": exc.code, "message": exc.message})

    return ClosingStreamingResponse(events(), chunks)
