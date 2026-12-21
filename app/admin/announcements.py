"""Announcements: notices shown on the home page and given to the assistant."""

from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.config import get_settings
from app.db import get_db
from app.manage import announcements
from app.manage.errors import InvalidInput

router = APIRouter(prefix="/admin/announcements", dependencies=[Depends(require_admin)])
PAGE = "/admin/announcements"


@router.get("", response_class=HTMLResponse)
def page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    today = datetime.now(get_settings().tz).date()
    active_ids = {a.id for a in announcements.active(db, today)}
    return render(request, "announcements.html", rows=announcements.all_(db), active_ids=active_ids, today=today)


@router.post("")
def add(request: Request, message: str = Form(""), starts_on: str = Form(""), ends_on: str = Form(""), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        announcements.create(db, announcements.AnnouncementInput(message, starts_on, ends_on))
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Announcement added.")


@router.post("/{announcement_id}/delete")
def delete(announcement_id: int, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        announcements.remove(db, announcement_id)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Announcement removed.")
