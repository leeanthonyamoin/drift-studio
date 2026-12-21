"""Update studio details: facts, venue hours and rules, and spaces."""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.db import get_db
from app.manage import studio
from app.manage.errors import InvalidInput

router = APIRouter(prefix="/admin/studio", dependencies=[Depends(require_admin)])
PAGE = "/admin/studio"
FACT_PREFIX = "fact:"


@router.get("", response_class=HTMLResponse)
def page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return render(request, "studio.html", sections=studio.SECTIONS, fields=studio.fields(db), venues=studio.venues(db), prefix=FACT_PREFIX)


@router.post("/facts")
async def save_facts(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    form = await request.form()
    values = {k.removeprefix(FACT_PREFIX): str(v) for k, v in form.items() if k.startswith(FACT_PREFIX)}
    try:
        changed = studio.update_facts(db, values)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok=f"Saved ({changed} changed).")


@router.post("/venues/{venue_id}")
def save_venue(
    venue_id: str,
    request: Request,
    address: str = Form(""),
    open_time: str = Form(""),
    close_time: str = Form(""),
    days: str = Form(""),
    minimum_booking_hours: str = Form(""),
    minimum_notice_hours: str = Form(""),
    booking_url: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    same_origin(request)
    data = studio.VenueInput(address, open_time, close_time, days, minimum_booking_hours, minimum_notice_hours, booking_url)
    try:
        studio.update_venue(db, venue_id, data)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Venue saved.")


@router.post("/spaces/{space_id}")
def save_space(
    space_id: str,
    request: Request,
    name: str = Form(""),
    size_sqm: str = Form(""),
    rate_php_per_hour: str = Form(""),
    capacity_pax: str = Form(""),
    capacity_is_max: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    same_origin(request)
    try:
        studio.update_space(db, space_id, studio.SpaceInput(name, size_sqm, rate_php_per_hour, capacity_pax, capacity_is_max == "on"))
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Space saved.")
