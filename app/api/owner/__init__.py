"""Owner API: one router per owner screen; every route needs the owner's session cookie."""

from fastapi import APIRouter

from app.api.owner import announcements, bookings, classes, data, faqs, leads, studio

router = APIRouter(prefix="/owner")
for module in (data, leads, classes, bookings, studio, faqs, announcements):
    router.include_router(module.router)
