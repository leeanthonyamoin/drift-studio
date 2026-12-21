"""Update booking schedule: confirmed bookings, and the rental requests inbox that feeds them."""

from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.config import get_settings
from app.db import get_db
from app.manage import bookings, leads, studio
from app.manage.errors import InvalidInput

router = APIRouter(prefix="/admin/bookings", dependencies=[Depends(require_admin)])
PAGE = "/admin/bookings"


@router.get("", response_class=HTMLResponse)
def page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    today = datetime.now(get_settings().tz).date()
    spaces = studio.spaces(db)
    return render(
        request,
        "bookings.html",
        schedule=bookings.schedule(db, today),
        requests=leads.inbox(db, kind="rental_inquiry"),
        spaces=spaces,
        space_names={s.id: s.name for s in spaces},
        statuses=leads.STATUSES,
        today=today,
    )


@router.post("")
def add(
    request: Request,
    space_id: str = Form(""),
    booking_date: str = Form(""),
    start_time: str = Form(""),
    end_time: str = Form(""),
    booked_for: str = Form(""),
    purpose: str = Form(""),
    note: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    same_origin(request)
    try:
        bookings.create(db, bookings.BookingInput(space_id, booking_date, start_time, end_time, booked_for, purpose, note))
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Booking added.")


@router.post("/{booking_id}/delete")
def delete(booking_id: int, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        bookings.remove(db, booking_id)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Booking removed.")


@router.post("/from-request/{lead_id}")
def book_request(lead_id: int, request: Request, space_id: str = Form(""), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        bookings.from_inquiry(db, lead_id, space_id or None)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Request booked and marked as booked.")
