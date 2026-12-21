"""Public pages: the home page and four view-only pages. Every visitor can open them; none can change data.

Each view page links to the owner screen that edits it (login required).
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.manage import announcements
from app.models import StudioFact
from app.pages import views
from app.pages.views import PAGE, PAGES

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _fact(db: Session, key: str) -> str | None:
    row = db.get(StudioFact, key)
    return row.value if row and row.verified and isinstance(row.value, str) else None


def _now() -> datetime:
    """Studio-local wall time, naive, matching how class times are stored."""
    return datetime.now(get_settings().tz).replace(tzinfo=None)


def _render(request: Request, name: str, active: str, **ctx: Any) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {"pages": PAGES, "active": active, "page": PAGE.get(active), **ctx})


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _render(
        request,
        "home.html",
        "home",
        tagline=_fact(db, "studio.tagline"),
        announcements=announcements.active(db, _now().date()),
    )


@router.get("/classes", response_class=HTMLResponse, include_in_schema=False)
def classes(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _render(request, "classes.html", "classes", sched=views.schedule(db, _now()))


@router.get("/rental", response_class=HTMLResponse, include_in_schema=False)
def rental(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _render(request, "rental.html", "rental", data=views.rental(db))


@router.get("/contact", response_class=HTMLResponse, include_in_schema=False)
def contact(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _render(request, "contact.html", "contact", data=views.contact(db))


@router.get("/faqs", response_class=HTMLResponse, include_in_schema=False)
def faqs(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _render(request, "faqs.html", "faqs", data=views.faqs(db))
