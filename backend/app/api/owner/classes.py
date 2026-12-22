"""Class details: the schedule visitors see on the site and in the chat."""

from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER, OwnerIn
from app.manage import classes
from app.models import StudioClass

router = APIRouter(prefix="/classes", dependencies=OWNER, tags=["owner: classes"])


class ClassIn(OwnerIn):
    coaches: str  # "MAVI" or "NIKKO x SOLEIL"
    style: str  # e.g. "HIP HOP (BEGINNER)"
    piece: str | None = None
    class_date: str  # YYYY-MM-DD
    start_time: str  # 19:00 or 7:00 PM
    price_php: str

    def to_input(self) -> classes.ClassInput:
        return classes.ClassInput(self.coaches, self.style, self.piece, self.class_date, self.start_time, self.price_php)


class ClassOut(BaseModel):
    id: int
    coaches: list[str]
    coach_raw: str
    style: str | None
    piece: str | None
    starts_at: datetime | None
    price_php: float | None
    added_by_owner: bool  # owner-added classes have negative catalog ids

    @classmethod
    def of(cls, row: StudioClass) -> "ClassOut":
        return cls(
            id=row.id,
            coaches=row.coaches,
            coach_raw=row.coach_raw,
            style=row.style,
            piece=row.piece,
            starts_at=row.starts_at,
            price_php=row.price_php,
            added_by_owner=row.shopify_variant_id < 0,
        )


@router.get("", response_model=list[ClassOut])
def list_classes(db: Session = Depends(get_db)) -> list[ClassOut]:
    return [ClassOut.of(r) for r in classes.upcoming(db, studio_now().date())]


@router.get("/{class_id}", response_model=ClassOut)
def get_class(class_id: int, db: Session = Depends(get_db)) -> ClassOut:
    return ClassOut.of(classes.get(db, class_id))


@router.post("", response_model=ClassOut, status_code=201)
def add(body: ClassIn, db: Session = Depends(get_db)) -> ClassOut:
    return ClassOut.of(classes.create(db, body.to_input()))


@router.put("/{class_id}", response_model=ClassOut)
def edit(class_id: int, body: ClassIn, db: Session = Depends(get_db)) -> ClassOut:
    return ClassOut.of(classes.update(db, class_id, body.to_input()))


@router.delete("/{class_id}", status_code=204)
def delete(class_id: int, db: Session = Depends(get_db)) -> Response:
    classes.remove(db, class_id)
    return Response(status_code=204)
