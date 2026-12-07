"""One-off script to bootstrap the first admin user.

Since there's no admin UI yet (the ``PATCH /users/{id}/role`` endpoint
itself requires an existing admin to call it), this script promotes a
single user to ``admin`` directly in the database. Run it once, manually,
after that user has logged in at least once (so their row exists).

Usage:
    cd backend
    SEED_ADMIN_EMAIL=you@example.com python -m scripts.seed_admin
# or
    python -m scripts.seed_admin --email you@example.com
# or
    python -m scripts.seed_admin --username some_user
"""
import argparse
import os
import sys

from app.database import SessionLocal
from app.models import User, UserRole


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", default=os.environ.get("SEED_ADMIN_EMAIL"))
    parser.add_argument("--username", default=os.environ.get("SEED_ADMIN_USERNAME"))
    args = parser.parse_args()

    if not args.email and not args.username:
        parser.error(
            "Provide --email or --username (or SEED_ADMIN_EMAIL/SEED_ADMIN_USERNAME)"
        )

    db = SessionLocal()
    try:
        query = db.query(User)
        if args.email:
            query = query.filter(User.email == args.email)
        else:
            query = query.filter(User.username == args.username)
        user = query.one_or_none()

        if user is None:
            print(
                f"No user found for {args.email or args.username!r}. "
                "They must log in at least once first (so their row exists).",
                file=sys.stderr,
            )
            return 1

        if user.role == UserRole.admin:
            print(f"{user.username} ({user.email}) is already admin.")
            return 0

        user.role = UserRole.admin
        db.add(user)
        db.commit()
        print(f"Promoted {user.username} ({user.email}) to admin.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
