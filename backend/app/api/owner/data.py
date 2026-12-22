"""Dashboard counts, data health (what the assistant doesn't know yet), class sync and embed code."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER
from app.config import get_settings
from app.manage import bookings, class_bookings, classes
from app.manage.embed import snippet
from app.models import Camp, Faq, Lead, StudioClass, StudioFact, SyncRun, Venue
from app.sync.shopify import run_sync

router = APIRouter(dependencies=OWNER, tags=["owner: data"])


class SummaryOut(BaseModel):
    new_leads: int
    upcoming_bookings: int  # studio rentals
    class_bookings: int  # spots booked in upcoming classes
    upcoming_classes: int
    unanswered_faqs: int


class Gap(BaseModel):
    where: str
    field: str


class UnparsedClass(BaseModel):
    id: int
    coach_raw: str
    title_raw: str
    parse_error: str | None
    last_seen_at: datetime


class SyncRunOut(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime | None
    ok: bool
    parsed: int
    unparsed: int
    error: str | None

    model_config = {"from_attributes": True}


class DataHealthOut(BaseModel):
    gaps: list[Gap]
    unparsed: list[UnparsedClass]
    runs: list[SyncRunOut]
    sync_enabled: bool


class EmbedOut(BaseModel):
    snippet: str
    allowed_origins: list[str]


@router.get("/summary", response_model=SummaryOut)
def summary(db: Session = Depends(get_db)) -> SummaryOut:
    today = studio_now().date()
    return SummaryOut(
        new_leads=db.scalar(select(func.count(Lead.id)).where(Lead.status == "new")) or 0,
        upcoming_bookings=len(bookings.schedule(db, today)),
        class_bookings=sum(b.spots for b, _ in class_bookings.upcoming(db, today)),
        upcoming_classes=len(classes.upcoming(db, today, days=7)),
        unanswered_faqs=db.scalar(select(func.count(Faq.id)).where(Faq.verified.is_(False))) or 0,
    )


@router.get("/data-health", response_model=DataHealthOut)
def data_health(db: Session = Depends(get_db)) -> DataHealthOut:
    gaps: list[Gap] = [
        Gap(where="Studio fact", field=f.key)
        for f in db.scalars(select(StudioFact).where(StudioFact.verified.is_(False)).order_by(StudioFact.key))
    ]
    for v in db.scalars(select(Venue)):
        gaps += [Gap(where=f"Venue: {v.name}", field=k) for k in v.unknown]
        for s in v.spaces:
            gaps += [
                Gap(where=f"Space: {s.name}", field=f)
                for f in ("size_sqm", "rate_php_per_hour", "capacity_pax")
                if getattr(s, f) is None
            ]
    for c in db.scalars(select(Camp)):
        gaps += [Gap(where=f"Camp: {c.name}", field=k) for k in c.unknown]
        gaps += [Gap(where=f"Camp: {c.name}", field=f"price for {s.title}") for s in c.sessions if not s.price_verified]
    gaps += [Gap(where="FAQ", field=f.question) for f in db.scalars(select(Faq).where(Faq.verified.is_(False)))]
    unparsed = db.scalars(
        select(StudioClass)
        .where(StudioClass.parse_ok.is_(False), StudioClass.removed_at.is_(None))
        .order_by(StudioClass.last_seen_at.desc())
    ).all()
    runs = db.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(10)).all()
    settings = get_settings()
    return DataHealthOut(
        gaps=gaps,
        unparsed=[
            UnparsedClass(id=c.id, coach_raw=c.coach_raw, title_raw=c.title_raw, parse_error=c.parse_error, last_seen_at=c.last_seen_at)
            for c in unparsed
        ],
        runs=[SyncRunOut.model_validate(r) for r in runs],
        sync_enabled=bool(settings.sync_enabled and settings.shopify_store_url),
    )


@router.post("/sync", response_model=SyncRunOut)
def sync_now(db: Session = Depends(get_db)) -> SyncRun:
    if not get_settings().shopify_store_url:
        raise HTTPException(409, "There is no store to sync from (SHOPIFY_STORE_URL is empty).")
    return run_sync(db)


@router.get("/embed", response_model=EmbedOut)
def embed(request: Request) -> EmbedOut:
    settings = get_settings()
    return EmbedOut(snippet=snippet(settings.widget_script_url, str(request.base_url)), allowed_origins=settings.widget_origins)
