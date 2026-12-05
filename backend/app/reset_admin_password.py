from __future__ import annotations

import getpass
import os
import secrets
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from .security import hash_password

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from .models import User


def _prompt_render_database_url() -> tuple[str, str]:
    database_url = getpass.getpass("Render external PostgreSQL URL (hidden): ").strip()
    parsed_url = urlsplit(database_url)
    hostname = parsed_url.hostname
    if (
        parsed_url.scheme not in {"postgres", "postgresql", "postgresql+psycopg"}
        or hostname is None
        or not hostname.endswith(".render.com")
    ):
        raise SystemExit("A Render external PostgreSQL URL is required; no account was changed.")
    return database_url, hostname


def reset_existing_admin_password(db: Session, user: User | None, new_password: str) -> None:
    if db.get_bind().dialect.name != "postgresql":
        raise RuntimeError("Administrator password resets are only allowed against PostgreSQL.")
    if user is None or user.role != "admin":
        raise ValueError("Only an existing administrator account can be reset.")
    if len(new_password) < 12:
        raise ValueError("The new password must be at least 12 characters.")

    user.password_hash = hash_password(new_password)
    db.commit()


def main() -> None:
    database_url, database_host = _prompt_render_database_url()
    previous_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url

    try:
        from sqlalchemy import select

        from .database import SessionLocal
        from .models import User

        email = input("Existing administrator email: ").strip().lower()
        if not email:
            raise SystemExit("An administrator email is required; no account was changed.")

        with SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                raise SystemExit("The selected database is not PostgreSQL; no account was changed.")

            user = db.scalar(select(User).where(User.email == email))
            if user is None or user.role != "admin":
                raise SystemExit("No existing administrator account matches that email; no account was changed.")

            print(f"Found an existing administrator on {database_host}.")
            new_password = getpass.getpass("New password (at least 12 characters, hidden): ")
            if len(new_password) < 12:
                raise SystemExit("The new password must be at least 12 characters; no account was changed.")

            confirmation = getpass.getpass("Confirm new password (hidden): ")
            if not secrets.compare_digest(new_password, confirmation):
                raise SystemExit("The passwords did not match; no account was changed.")

            if input("Type RESET to change only this administrator's password: ").strip() != "RESET":
                raise SystemExit("Reset cancelled; no account was changed.")

            reset_existing_admin_password(db, user, new_password)
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

    print("Administrator password reset successfully. Sign in with the new password.")


if __name__ == "__main__":
    main()
