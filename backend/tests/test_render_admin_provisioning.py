from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.provision_render_admin import provision_admin_account
from app.security import verify_password


def postgres_session():
    db = Mock()
    db.get_bind.return_value.dialect.name = "postgresql"
    return db


def test_provision_creates_admin_on_postgresql():
    db = postgres_session()

    action = provision_admin_account(
        db,
        None,
        "owner@example.com",
        "Station Administrator",
        "a-new-test-password-2026",
    )

    created_user = db.add.call_args.args[0]
    assert action == "created"
    assert created_user.email == "owner@example.com"
    assert created_user.role == "admin"
    assert verify_password("a-new-test-password-2026", created_user.password_hash)
    db.commit.assert_called_once_with()


def test_provision_updates_existing_account_as_admin():
    existing_user = SimpleNamespace(
        email="owner@example.com",
        full_name="Old Name",
        password_hash="old-hash",
        role="player",
    )
    db = postgres_session()

    action = provision_admin_account(
        db,
        existing_user,
        "owner@example.com",
        "Station Administrator",
        "a-new-test-password-2026",
    )

    assert action == "updated"
    assert existing_user.full_name == "Station Administrator"
    assert existing_user.role == "admin"
    assert verify_password("a-new-test-password-2026", existing_user.password_hash)
    db.commit.assert_called_once_with()


def test_provision_refuses_sqlite():
    db = Mock()
    db.get_bind.return_value.dialect.name = "sqlite"

    with pytest.raises(RuntimeError, match="only allowed against PostgreSQL"):
        provision_admin_account(
            db,
            None,
            "owner@example.com",
            "Station Administrator",
            "a-new-test-password-2026",
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    ("email", "full_name", "password", "message"),
    [
        ("", "Station Administrator", "a-new-test-password-2026", "email and name"),
        ("owner@example.com", "", "a-new-test-password-2026", "email and name"),
        ("owner@example.com", "Station Administrator", "too-short", "at least 12"),
    ],
)
def test_provision_rejects_invalid_input(email, full_name, password, message):
    db = postgres_session()

    with pytest.raises(ValueError, match=message):
        provision_admin_account(db, None, email, full_name, password)

    db.add.assert_not_called()
    db.commit.assert_not_called()
