"""Coach profiles, picked from when adding a class."""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER, OwnerIn
from app.manage import coaches
from app.models import Coach

router = APIRouter(prefix="/coaches", dependencies=OWNER, tags=["owner: coaches"])


class CoachIn(OwnerIn):
    name: str
    styles: str | None = None
    contact: str | None = None
    bio: str | None = None

    def to_input(self) -> coaches.CoachInput:
        return coaches.CoachInput(**self.model_dump())


class CoachOut(BaseModel):
    id: int
    name: str
    styles: str | None
    contact: str | None
    bio: str | None
    upcoming_classes: int


def _out(db: Session, rows: list[Coach]) -> list[CoachOut]:
    counts = coaches.upcoming_counts(db, studio_now())
    return [
        CoachOut(id=c.id, name=c.name, styles=c.styles, contact=c.contact, bio=c.bio, upcoming_classes=counts.get(c.name.lower(), 0))
        for c in rows
    ]


@router.get("", response_model=list[CoachOut])
def list_coaches(db: Session = Depends(get_db)) -> list[CoachOut]:
    return _out(db, coaches.all_(db))


@router.post("", response_model=CoachOut, status_code=201)
def add_coach(body: CoachIn, db: Session = Depends(get_db)) -> CoachOut:
    return _out(db, [coaches.create(db, body.to_input())])[0]


@router.put("/{coach_id}", response_model=CoachOut)
def edit_coach(coach_id: int, body: CoachIn, db: Session = Depends(get_db)) -> CoachOut:
    return _out(db, [coaches.update(db, coach_id, body.to_input())])[0]


@router.delete("/{coach_id}", status_code=204)
def delete_coach(coach_id: int, db: Session = Depends(get_db)) -> Response:
    coaches.remove(db, coach_id, studio_now())
    return Response(status_code=204)
