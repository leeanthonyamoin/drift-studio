"""What every owner router shares: the login requirement and lenient input models."""

from fastapi import Depends
from pydantic import BaseModel, ConfigDict

from app.api.deps import require_owner

OWNER = [Depends(require_owner)]


class OwnerIn(BaseModel):
    """Owner form fields arrive as text; the app/manage services parse and validate them.

    Numbers are accepted too (a price of 350 or "350"), and unknown fields are refused.
    """

    model_config = ConfigDict(coerce_numbers_to_str=True, extra="forbid")


class Saved(BaseModel):
    ok: bool = True
    message: str
