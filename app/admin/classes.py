"""Update class details: the schedule visitors see in the chat."""

from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.config import get_settings
from app.db import get_db
from app.manage import classes
from app.manage.errors import InvalidInput

router = APIRouter(prefix="/admin/classes", dependencies=[Depends(require_admin)])
PAGE = "/admin/classes"


def _form(coaches: str = Form(""), style: str = Form(""), piece: str = Form(""), class_date: str = Form(""),
          start_time: str = Form(""), price_php: str = Form("")) -> classes.ClassInput:
    return classes.ClassInput(coaches, style, piece, class_date, start_time, price_php)


@router.get("", response_class=HTMLResponse)
def page(request: Request, edit: int | None = None, db: Session = Depends(get_db)) -> HTMLResponse:
    today = datetime.now(get_settings().tz).date()
    editing = None
    if edit is not None:
        try:
            editing = classes.get(db, edit)
        except InvalidInput as exc:
            return render(request, "classes.html", rows=classes.upcoming(db, today), editing=None, error=str(exc))
    return render(request, "classes.html", rows=classes.upcoming(db, today), editing=editing)


@router.post("")
def add(request: Request, data: classes.ClassInput = Depends(_form), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        row = classes.create(db, data)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok=f"Added {row.style} with {row.coach_raw}.")


@router.post("/{class_id}")
def edit(class_id: int, request: Request, data: classes.ClassInput = Depends(_form), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        classes.update(db, class_id, data)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Class updated.")


@router.post("/{class_id}/delete")
def delete(class_id: int, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        classes.remove(db, class_id)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="Class removed.")
