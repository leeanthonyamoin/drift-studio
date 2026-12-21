"""Rendering owner pages and redirecting back with a short message."""

from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def render(request: Request, name: str, **ctx: Any) -> HTMLResponse:
    ctx.setdefault("ok", request.query_params.get("ok"))
    ctx.setdefault("error", request.query_params.get("error"))
    return templates.TemplateResponse(request, name, ctx)


def back(url: str, *, ok: str | None = None, error: str | None = None) -> RedirectResponse:
    params = {k: v for k, v in (("ok", ok), ("error", error)) if v}
    return RedirectResponse(f"{url}?{urlencode(params)}" if params else url, status_code=303)
