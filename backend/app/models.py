"""Database tables. Names follow GLOSSARY.md.

Datetimes for studio things (class start times, rental dates) are naive
studio-local time (Asia/Manila). Audit timestamps (created_at, synced_at...)
are naive UTC.
"""

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --- Facts seeded from data/studio.json -------------------------------------


class StudioFact(Base):
    """A key/value fact. `verified=False` means it is an Unverified Fact."""

    __tablename__ = "studio_facts"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JsonType, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    source_url: Mapped[str | None] = mapped_column(String(500))


class Venue(Base):
    __tablename__ = "venues"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str | None] = mapped_column(String(300))
    open_time: Mapped[str | None] = mapped_column(String(5))
    close_time: Mapped[str | None] = mapped_column(String(5))
    days: Mapped[str | None] = mapped_column(String(50))
    min_booking_hours: Mapped[float | None] = mapped_column(Float)
    min_notice_hours: Mapped[float | None] = mapped_column(Float)
    booking_url: Mapped[str | None] = mapped_column(String(500))
    source_url: Mapped[str | None] = mapped_column(String(500))
    unknown: Mapped[list[str]] = mapped_column(JsonType, default=list)
    spaces: Mapped[list["Space"]] = relationship(back_populates="venue", order_by="Space.position")


class Space(Base):
    __tablename__ = "spaces"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(100))
    label: Mapped[str | None] = mapped_column(String(100))
    size_sqm: Mapped[int | None] = mapped_column(Integer)
    rate_php_per_hour: Mapped[int | None] = mapped_column(Integer)
    capacity_pax: Mapped[int | None] = mapped_column(Integer)
    capacity_is_max: Mapped[bool] = mapped_column(Boolean, default=False)
    venue: Mapped[Venue] = relationship(back_populates="spaces")


class Policy(Base):
    __tablename__ = "policies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str | None] = mapped_column(ForeignKey("venues.id"))
    topic: Mapped[str] = mapped_column(String(50))
    position: Mapped[int] = mapped_column(Integer, default=0)
    body: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(500))


class Faq(Base):
    __tablename__ = "faqs"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    question: Mapped[str] = mapped_column(String(300))
    answer: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    source_url: Mapped[str | None] = mapped_column(String(500))
    handoff_reason: Mapped[str | None] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)


class Camp(Base):
    __tablename__ = "camps"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))  # upcoming | running | ended
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    year_inferred: Mapped[bool] = mapped_column(Boolean, default=False)
    format: Mapped[str | None] = mapped_column(Text)
    page_url: Mapped[str | None] = mapped_column(String(500))
    unknown: Mapped[list[str]] = mapped_column(JsonType, default=list)
    sessions: Mapped[list["CampClass"]] = relationship(back_populates="camp", order_by="CampClass.id")


class CampClass(Base):
    """One coach's weekly class inside a Camp."""

    __tablename__ = "camp_classes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camp_id: Mapped[str] = mapped_column(ForeignKey("camps.id"))
    title: Mapped[str] = mapped_column(String(150))
    coaches: Mapped[list[str]] = mapped_column(JsonType, default=list)
    is_collab: Mapped[bool] = mapped_column(Boolean, default=False)
    style: Mapped[str | None] = mapped_column(String(80))
    level: Mapped[str | None] = mapped_column(String(80))
    weekday: Mapped[str | None] = mapped_column(String(12))
    start_time: Mapped[str | None] = mapped_column(String(5))
    end_time: Mapped[str | None] = mapped_column(String(5))
    first_date: Mapped[date | None] = mapped_column(Date)
    last_date: Mapped[date | None] = mapped_column(Date)
    listed_price_php: Mapped[int | None] = mapped_column(Integer)
    price_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str | None] = mapped_column(Text)
    camp: Mapped[Camp] = relationship(back_populates="sessions")


# --- Classes synced from the public Shopify catalog -------------------------


class StudioClass(Base):
    """One Class (a Shopify variant). Only rows with parse_ok are shown to visitors."""

    __tablename__ = "classes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shopify_variant_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    shopify_product_id: Mapped[int] = mapped_column(BigInteger)
    product_handle: Mapped[str] = mapped_column(String(200))
    product_url: Mapped[str] = mapped_column(String(500))
    coach_raw: Mapped[str] = mapped_column(String(200))
    title_raw: Mapped[str] = mapped_column(String(300))
    coaches: Mapped[list[str]] = mapped_column(JsonType, default=list)
    is_collab: Mapped[bool] = mapped_column(Boolean, default=False)
    style: Mapped[str | None] = mapped_column(String(120))
    piece: Mapped[str | None] = mapped_column(String(200))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)  # studio-local
    price_php: Mapped[float | None] = mapped_column(Float)
    capacity: Mapped[int | None] = mapped_column(Integer)  # None = not set: no online booking
    parse_ok: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    parse_error: Mapped[str | None] = mapped_column(String(200))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Coach(Base):
    """A coach's profile. Classes refer to coaches by name (see app/manage/coaches.py)."""

    __tablename__ = "coaches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    styles: Mapped[str | None] = mapped_column(String(200))
    contact: Mapped[str | None] = mapped_column(String(200))  # owner only, never public
    bio: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ClassBooking(Base):
    """A visitor holding one or more spots in a Class. Cancelling deletes the row."""

    __tablename__ = "class_bookings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    contact: Mapped[str] = mapped_column(String(200))
    spots: Mapped[int] = mapped_column(Integer, default=1)
    source: Mapped[str] = mapped_column(String(10), default="web")  # web | chat | owner
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SyncRun(Base):
    __tablename__ = "sync_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    products: Mapped[int] = mapped_column(Integer, default=0)
    variants: Mapped[int] = mapped_column(Integer, default=0)
    parsed: Mapped[int] = mapped_column(Integer, default=0)
    unparsed: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)


# --- Conversations and Leads ------------------------------------------------


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    channel: Mapped[str] = mapped_column(String(30), default="web")
    external_id: Mapped[str | None] = mapped_column(String(200))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_message_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", order_by="Message.id", cascade="all, delete-orphan"
    )
    leads: Mapped[list["Lead"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    """One Chat Completions message dict (user / system / assistant / tool), stored
    exactly as sent to the LLM. History is append-only."""

    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant | system
    content: Mapped[Any] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    stop_reason: Mapped[str | None] = mapped_column(String(30))
    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Lead(Base):
    """A Rental Inquiry or a Handoff."""

    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))  # rental_inquiry | handoff
    handoff_reason: Mapped[str | None] = mapped_column(String(30))
    name: Mapped[str | None] = mapped_column(String(150))
    contact: Mapped[str | None] = mapped_column(String(200))
    question: Mapped[str | None] = mapped_column(Text)
    rental_date: Mapped[date | None] = mapped_column(Date)
    start_time: Mapped[str | None] = mapped_column(String(5))
    duration_hours: Mapped[float | None] = mapped_column(Float)
    pax: Mapped[int | None] = mapped_column(Integer)
    purpose: Mapped[str | None] = mapped_column(String(200))
    space_id: Mapped[str | None] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), default="new")  # new | contacted | booked | closed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    conversation: Mapped[Conversation | None] = relationship(back_populates="leads")


# --- Owner-managed: bookings and announcements ------------------------------


class Booking(Base):
    """A confirmed Rental of one Space for a time range on one day (studio-local).

    space_id is a plain reference, not a foreign key, so re-seeding Spaces with
    `scripts.seed --force` never fails or deletes bookings.
    """

    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    space_id: Mapped[str] = mapped_column(String(50), index=True)
    booking_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[str] = mapped_column(String(5))  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5))  # HH:MM, after start_time
    booked_for: Mapped[str] = mapped_column(String(150))
    purpose: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)
    lead_id: Mapped[int | None] = mapped_column(Integer)  # the Rental Inquiry it came from, if any
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OwnerAccount(Base):
    """The owner's login. There is one, and only a salted hash of its password is stored."""

    __tablename__ = "owner_accounts"
    username: Mapped[str] = mapped_column(String(100), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OwnerSession(Base):
    """One signed-in owner browser. The cookie holds a random token; only its hash is stored."""

    __tablename__ = "owner_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class AuditEvent(Base):
    """One owner change or login attempt: who, what and when. Never what was typed."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    username: Mapped[str | None] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(200))  # "login", "login failed", "password changed" or "DELETE /api/v1/owner/leads/4"


class RateHit(Base):
    """One counted request, for rate limits. The key is a salted hash."""

    __tablename__ = "rate_hits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, index=True)


class Announcement(Base):
    """A short notice from the owner, shown on the home page and given to the assistant while active."""

    __tablename__ = "announcements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message: Mapped[str] = mapped_column(String(500))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)  # inclusive; None = until removed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
