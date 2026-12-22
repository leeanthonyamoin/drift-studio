"""Owner API: one router per owner screen; every route needs the owner's session cookie."""

from fastapi import APIRouter

from app.api.owner import announcements, bookings, class_bookings, classes, coaches, data, faqs, leads, studio

router = APIRouter(prefix="/owner")
for module in (data, leads, classes, coaches, class_bookings, bookings, studio, faqs, announcements):
    router.include_router(module.router)
