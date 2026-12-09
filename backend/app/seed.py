"""Create the first admin user (and optional demo users).

    python -m app.seed --admin-email admin@company.com --admin-password '...'
    python -m app.seed --demo        # adds requester/legal/finance/executive/admin @example.com, password 'password123'
"""
import argparse
import os

from sqlalchemy import select

from .config import Settings
from .db import Base, make_engine, make_session_factory
from .models import Role, User
from .security import hash_password


def upsert_user(session, email: str, name: str, role: Role, password: str) -> bool:
    if session.scalar(select(User).where(User.email == email.lower())):
        return False
    session.add(User(email=email.lower(), full_name=name, role=role, hashed_password=hash_password(password)))
    return True


DEMO_PASSWORD = "password123"


def ensure_demo_users(session_factory) -> None:
    """Idempotently create one demo user per role. Safe if two cold starts race."""
    from sqlalchemy.exc import IntegrityError

    with session_factory() as session:
        for role in Role:
            upsert_user(session, f"{role.value}@example.com", f"Demo {role.value.title()}", role, DEMO_PASSWORD)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-email")
    parser.add_argument("--admin-password", default=os.environ.get("CLM_ADMIN_PASSWORD"),
                        help="defaults to $CLM_ADMIN_PASSWORD (e.g. injected from Secret Manager)")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    settings = Settings()
    engine = make_engine(settings.database_url)
    if settings.create_tables_on_startup:
        Base.metadata.create_all(engine)
    with make_session_factory(engine)() as session:
        if args.admin_email and args.admin_password:
            created = upsert_user(session, args.admin_email, "Administrator", Role.ADMIN, args.admin_password)
            print(f"admin {args.admin_email}: {'created' if created else 'already exists'}")
        if args.demo:
            for role in Role:
                created = upsert_user(session, f"{role.value}@example.com", f"Demo {role.value.title()}", role,
                                      DEMO_PASSWORD)
                print(f"{role.value}@example.com: {'created' if created else 'already exists'}")
        session.commit()


if __name__ == "__main__":
    main()
