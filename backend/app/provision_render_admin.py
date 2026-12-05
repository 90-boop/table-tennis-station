from __future__ import annotations

import getpass
import os
import secrets
from typing import TYPE_CHECKING

from .reset_admin_password import prompt_render_database_url
from .security import hash_password

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from .models import User


def provision_admin_account(
    db: Session,
    existing_user: User | None,
    email: str,
    full_name: str,
    new_password: str,
) -> str:
    if db.get_bind().dialect.name != "postgresql":
        raise RuntimeError("Administrator provisioning is only allowed against PostgreSQL.")
    if not email or not full_name:
        raise ValueError("An administrator email and name are required.")
    if len(new_password) < 12:
        raise ValueError("The new password must be at least 12 characters.")

    password_hash = hash_password(new_password)
    if existing_user is None:
        from .models import User as UserModel

        db.add(
            UserModel(
                full_name=full_name,
                email=email,
                password_hash=password_hash,
                role="admin",
            )
        )
        action = "created"
    else:
        existing_user.full_name = full_name
        existing_user.email = email
        existing_user.password_hash = password_hash
        existing_user.role = "admin"
        action = "updated"

    db.commit()
    return action


def main() -> None:
    database_url, database_host = prompt_render_database_url()
    previous_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url

    try:
        from sqlalchemy import select

        from .database import SessionLocal
        from .models import User

        email = input("Administrator email: ").strip().lower()
        if not email:
            raise SystemExit("An administrator email is required; no account was changed.")

        full_name = input("Administrator name [Station Administrator]: ").strip()
        if not full_name:
            full_name = "Station Administrator"

        new_password = getpass.getpass("New administrator password (at least 12 characters, hidden): ")
        if len(new_password) < 12:
            raise SystemExit("The new password must be at least 12 characters; no account was changed.")

        confirmation = getpass.getpass("Confirm new password (hidden): ")
        if not secrets.compare_digest(new_password, confirmation):
            raise SystemExit("The passwords did not match; no account was changed.")

        with SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                raise SystemExit("The selected database is not PostgreSQL; no account was changed.")

            existing_user = db.scalar(select(User).where(User.email == email))
            action = "create" if existing_user is None else "update/promote"
            print(f"Target Render database host: {database_host}.")
            if input(f"Type PROVISION to {action} this administrator account: ").strip() != "PROVISION":
                raise SystemExit("Provisioning cancelled; no account was changed.")

            result = provision_admin_account(db, existing_user, email, full_name, new_password)
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

    print(f"Administrator account {result} successfully on Render PostgreSQL.")


if __name__ == "__main__":
    main()
