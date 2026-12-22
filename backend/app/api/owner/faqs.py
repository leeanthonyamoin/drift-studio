"""FAQ editor. A question with no answer stays unconfirmed: the assistant hands it off."""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.owner._base import OWNER, OwnerIn
from app.manage import faqs
from app.models import Faq

router = APIRouter(prefix="/faqs", dependencies=OWNER, tags=["owner: faqs"])


class FaqIn(OwnerIn):
    question: str
    answer: str | None = None


class FaqOut(BaseModel):
    id: str
    question: str
    answer: str | None
    verified: bool

    model_config = {"from_attributes": True}


@router.get("", response_model=list[FaqOut])
def list_faqs(db: Session = Depends(get_db)) -> list[Faq]:
    return faqs.all_(db)


@router.post("", response_model=FaqOut, status_code=201)
def add(body: FaqIn, db: Session = Depends(get_db)) -> Faq:
    return faqs.create(db, faqs.FaqInput(body.question, body.answer))


@router.put("/{faq_id}", response_model=FaqOut)
def edit(faq_id: str, body: FaqIn, db: Session = Depends(get_db)) -> Faq:
    return faqs.update(db, faq_id, faqs.FaqInput(body.question, body.answer))


@router.delete("/{faq_id}", status_code=204)
def delete(faq_id: str, db: Session = Depends(get_db)) -> Response:
    faqs.remove(db, faq_id)
    return Response(status_code=204)
