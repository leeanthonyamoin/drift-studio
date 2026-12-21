"""Visitor chat: the backend side of the conversation loop.

The assistant service (drift-studio-assistant) decides what to say and which
tools to call; this package stores every message and runs those tools against
the database. See docs/adr/0002-three-services-backend-fronts-chat.md.
"""
