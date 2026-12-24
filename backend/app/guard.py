"""Checks around every request, before any route runs, and the headers on every answer."""

from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings, get_settings
from app.ratelimit import from_worker

MAX_BODY_BYTES = 256 * 1024
WIDGET_PATHS = ("/api/v1/public/", "/api/v1/chat")
TOO_LARGE = "That request is too large."


def _skips_the_worker(request: Request, settings: Settings) -> bool:
    """With PROXY_TOKEN set, the API only answers the Cloudflare Worker, or its protection could be walked around.
    Widgets on other sites call the backend directly, so what they need stays open when there are any."""
    path = request.url.path
    if not settings.proxy_token or not path.startswith("/api/") or from_worker(request, settings):
        return False
    return not (settings.widget_origins and path.startswith(WIDGET_PATHS))


class Guard:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        async def refuse(status: int, detail: str) -> None:
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send_with_headers)

        if _skips_the_worker(request, get_settings()):
            await refuse(403, "Please use the website.")
            return
        declared = request.headers.get("content-length", "0")
        if not declared.isdigit() or int(declared) > MAX_BODY_BYTES:
            await refuse(413, TOO_LARGE)
            return

        received = 0

        async def limited_receive() -> Message:
            # Content-Length can be missing, so count what really arrives too.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise HTTPException(413, TOO_LARGE)
            return message

        await self.app(scope, limited_receive, send_with_headers)
