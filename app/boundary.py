"""Checks applied before FastAPI parses JSON or multipart requests."""

import os
import secrets

from starlette.responses import JSONResponse


def service_token():
    token = os.environ["MCP_TOKEN"]
    if len(token) < 32:
        raise RuntimeError("Missing strong service token")
    return "Bearer " + token


class ServiceAuth:
    def __init__(self, app):
        self.app = app
        self.expected = service_token().encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            value = dict(scope["headers"]).get(b"authorization", b"")
            if not secrets.compare_digest(value, self.expected):
                return await JSONResponse({"detail": "Unauthorized"}, 401)(
                    scope, receive, send
                )
        await self.app(scope, receive, send)


class RequestBoundary:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        origin = headers.get(b"origin")
        if origin and origin != scope["scheme"].encode() + b"://" + headers.get(
            b"host", b""
        ):
            return await JSONResponse({"detail": "Invalid origin"}, 403)(
                scope, receive, send
            )
        limit = 4100000 if scope["path"] == "/voice" else 16384
        body = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body.extend(msg.get("body", b""))
            if len(body) > limit:
                return await JSONResponse({"detail": "Request too large"}, 413)(
                    scope, receive, send
                )
            if not msg.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)
