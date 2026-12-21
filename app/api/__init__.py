"""REST API, version 1: /api/v1/public, /api/v1/chat, /api/v1/auth and /api/v1/owner."""

from fastapi import APIRouter

from app.api import auth, chat, owner, public

router = APIRouter(prefix="/api/v1")
for module in (public, chat, auth, owner):
    router.include_router(module.router)
