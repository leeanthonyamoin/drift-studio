"""Data health: what the assistant doesn't know yet, and the class catalog sync."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.db import get_db
from app.models import Camp, Faq, StudioClass, StudioFact, SyncRun, Venue
from app.sync.shopify import run_sync

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


@router.get("/data", response_class=HTMLResponse)
def data_health(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    gaps: list[tuple[str, str]] = []
    gaps += [("Studio fact", f.key) for f in db.scalars(select(StudioFact).where(StudioFact.verified.is_(False)).order_by(StudioFact.key))]
    for v in db.scalars(select(Venue)):
        gaps += [(f"Venue: {v.name}", k) for k in v.unknown]
        for s in v.spaces:
            gaps += [(f"Space: {s.name}", f) for f in ("size_sqm", "rate_php_per_hour", "capacity_pax") if getattr(s, f) is None]
    for c in db.scalars(select(Camp)):
        gaps += [(f"Camp: {c.name}", k) for k in c.unknown]
        gaps += [(f"Camp: {c.name}", f"price for {s.title}") for s in c.sessions if not s.price_verified]
    gaps += [("FAQ", f.question) for f in db.scalars(select(Faq).where(Faq.verified.is_(False)))]
    unparsed = db.scalars(
        select(StudioClass).where(StudioClass.parse_ok.is_(False), StudioClass.removed_at.is_(None)).order_by(StudioClass.last_seen_at.desc())
    ).all()
    runs = db.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(10)).all()
    return render(request, "data.html", gaps=gaps, unparsed=unparsed, runs=runs)


@router.post("/sync")
def sync_now(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    run_sync(db)
    return back("/admin/data", ok="Sync finished.")
