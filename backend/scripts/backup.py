"""Back up the live database to an encrypted file, and prove the file restores. Needs Docker running.

    python -m scripts.backup --to "D:/Backups/drift-studio"
    python -m scripts.backup --check "D:/Backups/drift-studio/drift-20261225-020000.dump.gpg"

Reads BACKUP_DATABASE_URL and BACKUP_PASSPHRASE from .env.backup (never committed). Keep the
passphrase somewhere else too: without it the files can't be opened. Every new backup is restored
into a throwaway database before it counts, and files older than --keep-days are then deleted.
"""

import argparse
import os
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

IMAGE = "postgres:18"  # must not be older than the live database
NAME = re.compile(r"drift-(\d{8}-\d{6})\.dump\.gpg")

DUMP = r"""
set -euo pipefail
pg_dump --format=custom --no-owner --no-privileges "$BACKUP_DATABASE_URL" |
  gpg --batch --quiet --symmetric --cipher-algo AES256 --pinentry-mode loopback --passphrase-fd 3 3<<<"$BACKUP_PASSPHRASE"
"""
RESTORE = r"""
set -euo pipefail
gpg --batch --quiet --decrypt --pinentry-mode loopback --passphrase-fd 3 3<<<"$BACKUP_PASSPHRASE" > /tmp/dump
export PGDATA=/tmp/db PGHOST=/tmp
initdb --auth=trust > /dev/null
pg_ctl --silent --wait --log=/tmp/log --options="-c listen_addresses='' -k /tmp" start
createdb restored
pg_restore --exit-on-error --no-owner --no-privileges --dbname=restored /tmp/dump
for table in owner_accounts classes class_bookings leads conversations; do
  echo "  $table: $(psql -Atc "select count(*) from $table" restored)"
done
"""


def _docker(script: str, *env: str, **kwargs) -> None:
    # "-e NAME" with no value: Docker reads it from the environment, so secrets stay out of the command.
    flags = [part for name in env for part in ("-e", name)]
    subprocess.run(
        ["docker", "run", "--rm", "-i", "-u", "postgres", "-e", "GNUPGHOME=/tmp", *flags, "--entrypoint", "bash", IMAGE, "-c", script],
        check=True, **kwargs,
    )


def check(path: Path) -> None:
    print(f"Restoring {path.name} into a throwaway database:", flush=True)
    with path.open("rb") as file:
        _docker(RESTORE, "BACKUP_PASSPHRASE", stdin=file)


def backup(folder: Path, keep_days: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    path = folder / f"drift-{now:%Y%m%d-%H%M%S}.dump.gpg"
    part = path.with_suffix(".part")
    try:
        with part.open("wb") as file:
            _docker(DUMP, "BACKUP_DATABASE_URL", "BACKUP_PASSPHRASE", stdin=subprocess.DEVNULL, stdout=file)
        check(part)
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)
    for old in folder.iterdir():
        made = NAME.fullmatch(old.name)
        if made and datetime.strptime(made[1], "%Y%m%d-%H%M%S") < now - timedelta(days=keep_days):
            old.unlink()
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--to", type=Path, help="folder for the backups, outside this repo")
    group.add_argument("--check", type=Path, help="only test that this backup restores")
    parser.add_argument("--keep-days", type=int, default=30)
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[1] / ".env.backup")
    if len(os.environ.get("BACKUP_PASSPHRASE", "")) < 20:
        raise SystemExit("Set BACKUP_PASSPHRASE (20 characters or more) in .env.backup.")
    if args.to and not os.environ.get("BACKUP_DATABASE_URL"):
        raise SystemExit("Set BACKUP_DATABASE_URL in .env.backup.")
    try:
        if args.check:
            check(args.check)
        else:
            print(f"Saved {backup(args.to, args.keep_days)}")
    except subprocess.CalledProcessError:
        raise SystemExit("FAILED: no backup was saved, or this one does not restore. See the message above.") from None


if __name__ == "__main__":
    main()
