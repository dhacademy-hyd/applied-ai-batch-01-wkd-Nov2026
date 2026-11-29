"""A small, serializable error contract across the provider, MCP, and REST layers."""


class GenerationError(Exception):
    def __init__(self, code: str, message: str, upstream_status: int | None = None,
                 retry_after: str | None = None):
        super().__init__(message)
        self.payload = {"code": code, "message": message}
        if upstream_status is not None:
            self.payload["upstream_status"] = upstream_status
        if retry_after:
            self.payload["retry_after"] = retry_after

