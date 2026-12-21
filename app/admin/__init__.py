"""Owner screens. One router per screen; all require the owner login."""

from fastapi import APIRouter

from app.admin import announcements, bookings, classes, data, embed, faqs, leads, studio

router = APIRouter()
for module in (leads, data, classes, bookings, studio, faqs, announcements, embed):
    router.include_router(module.router)
