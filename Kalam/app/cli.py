"""Command-line tools.

    python -m app.cli backup                 make a database backup now
    python -m app.cli restore <file>         restore a backup (stop the app first)
    python -m app.cli make-admin <email>     give an existing account admin rights
"""
from __future__ import annotations

import sys

from sqlalchemy import select

from .db import User, db_session, init_db
from .services import maintenance


def main(argv: list[str]) -> int:
    init_db()
    if not argv:
        print(__doc__)
        return 1
    cmd, args = argv[0], argv[1:]
    if cmd == "backup":
        path = maintenance.backup_now()
        print(f"Backup saved: {path}" if path else "Nothing to back up (database not found or not SQLite).")
    elif cmd == "restore" and args:
        maintenance.restore(args[0])
        print("Restored. Start the app again.")
    elif cmd == "make-admin" and args:
        with db_session() as db:
            user = db.scalar(select(User).where(User.email == args[0].strip().lower()))
            if user is None:
                print("No account with that email.")
                return 1
            user.role = "admin"
            print("That account is now an admin.")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
