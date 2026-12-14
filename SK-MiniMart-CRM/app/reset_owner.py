"""Set a new password for the platform owner (the CEO login that sees tester feedback).

Run it on the server, inside the app container, and type the new password yourself:

    docker exec -it skcrm-app-1 sh -c "cd /src && python -m app.reset_owner"

Nothing is printed or stored in plain text: the password is hashed with bcrypt like every other login.
It also unlocks the account and shows how many feedback entries are waiting in the inbox.
"""
import getpass
import sys

from sqlalchemy import func, select

from .db import session_scope
from .models import Feedback, User
from .security import hash_password, password_problem


def reset(email: str | None, new_password: str) -> str:
    problem = password_problem(new_password)
    if problem:
        raise ValueError(problem)
    with session_scope() as db:
        q = select(User).where(User.is_platform_owner.is_(True))
        if email:
            q = select(User).where(func.lower(User.email) == email.lower())
        owner = db.scalars(q.order_by(User.id)).first()
        if not owner:
            raise LookupError("No platform owner login found.")
        owner.password_hash = hash_password(new_password)
        owner.failed_logins, owner.locked_until, owner.active = 0, None, True
        return owner.email


def main() -> None:
    email = sys.argv[1] if len(sys.argv) > 1 else None
    print("SK Mini Mart CRM: set a new owner (CEO) password.")
    pw = getpass.getpass("New password (10+ characters, letters and numbers): ")
    if pw != getpass.getpass("Type it again: "):
        sys.exit("The two passwords don't match. Nothing was changed.")
    try:
        who = reset(email, pw)
    except (ValueError, LookupError) as err:
        sys.exit(f"Not changed: {err}")
    with session_scope() as db:
        waiting = db.scalar(select(func.count()).select_from(Feedback))
    print(f"Done. Sign in as {who} with your new password.")
    print(f"Tester feedback waiting in the inbox: {waiting}. Open it from your name (top right) > Tester feedback, or /platform/feedback.")


if __name__ == "__main__":
    main()
