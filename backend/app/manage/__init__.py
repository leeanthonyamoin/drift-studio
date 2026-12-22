"""Owner-side services: one module per thing the owner can change.

Each module validates input and reads/writes the database; none of them
knows about HTTP. The admin routers (app/admin) call these, and the
assistant's tools read from some of them (bookings, announcements).
"""
