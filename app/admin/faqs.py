"""FAQ editor."""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.db import get_db
from app.manage import faqs
from app.manage.errors import InvalidInput

router = APIRouter(prefix="/admin/faqs", dependencies=[Depends(require_admin)])
PAGE = "/admin/faqs"


@router.get("", response_class=HTMLResponse)
def page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return render(request, "faqs.html", rows=faqs.all_(db))


@router.post("")
def add(request: Request, question: str = Form(""), answer: str = Form(""), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        faqs.create(db, faqs.FaqInput(question, answer))
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="FAQ added.")


@router.post("/{faq_id}")
def edit(faq_id: str, request: Request, question: str = Form(""), answer: str = Form(""), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        faqs.update(db, faq_id, faqs.FaqInput(question, answer))
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="FAQ saved.")


@router.post("/{faq_id}/delete")
def delete(faq_id: str, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    try:
        faqs.remove(db, faq_id)
    except InvalidInput as exc:
        return back(PAGE, error=str(exc))
    return back(PAGE, ok="FAQ deleted.")
