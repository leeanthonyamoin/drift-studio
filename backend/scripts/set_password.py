"""Set the owner's username and password in the database. Asks for the password, so it is never in a command.

    python -m scripts.set_password                    # keeps the username
    python -m scripts.set_password --username lee

Everyone who was logged in has to log in again.
"""

import argparse
import getpass

from app import auth
from app.config import get_settings
from app.db import init_db, session_factory

MIN_LENGTH = 8


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username")
    args = parser.parse_args()
    password = getpass.getpass("New password: ")
    if len(password) < MIN_LENGTH:
        raise SystemExit(f"Use at least {MIN_LENGTH} characters. Nothing was changed.")
    if getpass.getpass("Again: ") != password:
        raise SystemExit("The two passwords don't match. Nothing was changed.")
    init_db()
    with session_factory()() as db:
        current = auth.account(db)
        username = args.username or (current.username if current else get_settings().admin_username)
        auth.set_account(db, username, password)
    print(f"Owner login saved for {username}.")


if __name__ == "__main__":
    main()
