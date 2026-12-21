"""Widget embed code: the snippet for putting the chat bubble on another site."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.admin.auth import require_admin
from app.admin.templating import render
from app.config import get_settings
from app.manage.embed import snippet

router = APIRouter(prefix="/admin/embed", dependencies=[Depends(require_admin)])


@router.get("", response_class=HTMLResponse)
def page(request: Request) -> HTMLResponse:
    base = str(request.base_url)
    return render(request, "embed.html", snippet=snippet(base), allowed=get_settings().widget_origins)
