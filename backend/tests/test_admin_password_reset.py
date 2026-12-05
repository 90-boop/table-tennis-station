from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.reset_admin_password import _prompt_render_database_url, reset_existing_admin_password
from app.security import verify_password


def postgres_session():
    db = Mock()
    db.get_bind.return_value.dialect.name = "postgresql"
    return db


def test_reset_changes_only_an_existing_admin_password():
    admin = SimpleNamespace(role="admin", email="owner@example.com", password_hash="previous-hash")
    db = postgres_session()

    reset_existing_admin_password(db, admin, "a-new-test-password-2026")

    assert verify_password("a-new-test-password-2026", admin.password_hash)
    assert admin.email == "owner@example.com"
    assert admin.role == "admin"
    db.commit.assert_called_once_with()


def test_reset_does_not_change_non_admin_accounts():
    player = SimpleNamespace(role="player", password_hash="unchanged-hash")
    db = postgres_session()

    with pytest.raises(ValueError, match="existing administrator"):
        reset_existing_admin_password(db, player, "a-new-test-password-2026")

    assert player.password_hash == "unchanged-hash"
    db.commit.assert_not_called()


def test_reset_refuses_non_postgresql_databases():
    admin = SimpleNamespace(role="admin", password_hash="unchanged-hash")
    db = Mock()
    db.get_bind.return_value.dialect.name = "sqlite"

    with pytest.raises(RuntimeError, match="only allowed against PostgreSQL"):
        reset_existing_admin_password(db, admin, "a-new-test-password-2026")

    assert admin.password_hash == "unchanged-hash"
    db.commit.assert_not_called()


def test_reset_prompts_for_a_render_postgresql_url_without_echoing_it(monkeypatch):
    database_url = "postgresql://test-user:test-password@db.oregon-postgres.render.com/ttstation"
    monkeypatch.setattr("app.reset_admin_password.getpass.getpass", lambda _: database_url)

    assert _prompt_render_database_url() == (database_url, "db.oregon-postgres.render.com")


def test_reset_rejects_non_render_database_urls(monkeypatch):
    monkeypatch.setattr(
        "app.reset_admin_password.getpass.getpass",
        lambda _: "postgresql://user:password@localhost/tabletennis",
    )

    with pytest.raises(SystemExit, match="Render external PostgreSQL URL"):
        _prompt_render_database_url()


def test_reset_rejects_short_passwords_without_committing():
    admin = SimpleNamespace(role="admin", password_hash="unchanged-hash")
    db = postgres_session()

    with pytest.raises(ValueError, match="at least 12 characters"):
        reset_existing_admin_password(db, admin, "too-short")

    assert admin.password_hash == "unchanged-hash"
    db.commit.assert_not_called()
