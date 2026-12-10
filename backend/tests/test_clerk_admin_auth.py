import base64
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import clerk_auth, models
from app.database import Base, get_db
from app.main import app, user_from_header
from app.security import create_clerk_admin_token, create_token, decode_token, hash_password


def _b64url_uint(value: int) -> str:
    encoded = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(encoded).rstrip(b"=").decode("ascii")


def _signed_clerk_token(*, azp: str = "https://station.example", expired: bool = False):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    public_numbers = private_key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "kid": "clerk-test-key",
        "use": "sig",
        "alg": "RS256",
        "n": _b64url_uint(public_numbers.n),
        "e": _b64url_uint(public_numbers.e),
    }
    expiration = datetime.now(timezone.utc) - timedelta(minutes=1) if expired else datetime.now(timezone.utc) + timedelta(minutes=5)
    token = jwt.encode(
        {
            "iss": "https://clerk.example",
            "sub": "user_allowed",
            "azp": azp,
            "iat": datetime.now(timezone.utc),
            "exp": expiration,
        },
        private_pem,
        algorithm="RS256",
        headers={"kid": "clerk-test-key"},
    )
    return token, {"keys": [jwk]}


def test_clerk_session_token_is_verified_and_origin_checked(monkeypatch):
    token, jwks = _signed_clerk_token()
    monkeypatch.setattr(clerk_auth, "_load_jwks", lambda _url, refresh=False: jwks)

    claims = clerk_auth.verify_clerk_session_token(
        token,
        jwks_url="https://clerk.example/.well-known/jwks.json",
        issuer="https://clerk.example",
        authorized_parties=["https://station.example"],
    )

    assert claims["sub"] == "user_allowed"
    with pytest.raises(HTTPException) as error:
        clerk_auth.verify_clerk_session_token(
            token,
            jwks_url="https://clerk.example/.well-known/jwks.json",
            issuer="https://clerk.example",
            authorized_parties=["https://other.example"],
        )
    assert error.value.status_code == 401


def test_clerk_session_token_rejects_expired_signatures(monkeypatch):
    token, jwks = _signed_clerk_token(expired=True)
    monkeypatch.setattr(clerk_auth, "_load_jwks", lambda _url, refresh=False: jwks)

    with pytest.raises(HTTPException) as error:
        clerk_auth.verify_clerk_session_token(
            token,
            jwks_url="https://clerk.example/.well-known/jwks.json",
            issuer="https://clerk.example",
            authorized_parties=["https://station.example"],
        )
    assert error.value.status_code == 401


class TestClerkAdminEndpoint:
    def setup_method(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)

        def override_get_db():
            with self.Session() as db:
                yield db

        self.override_get_db = override_get_db
        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        with self.Session() as db:
            db.add_all(
                [
                    models.User(
                        full_name="Legacy Administrator",
                        email="legacy-admin@example.com",
                        password_hash=hash_password("legacy-admin-password"),
                        role="admin",
                    ),
                    models.User(
                        full_name="Player One",
                        email="player@example.com",
                        password_hash=hash_password("player-password"),
                        role="player",
                    ),
                ]
            )
            db.commit()

    def teardown_method(self):
        app.dependency_overrides.pop(get_db, None)
        self.engine.dispose()

    def test_only_allowlisted_clerk_user_receives_admin_session(self, monkeypatch):
        monkeypatch.setenv("CLERK_ISSUER", "https://clerk.example")
        monkeypatch.setenv("CLERK_JWKS_URL", "https://clerk.example/.well-known/jwks.json")
        monkeypatch.setenv("CLERK_ADMIN_USER_ID", "user_allowed")
        monkeypatch.setenv("FRONTEND_ORIGINS", "https://station.example")
        monkeypatch.setattr(
            "app.main.verify_clerk_session_token",
            lambda *_args, **_kwargs: {"sub": "user_allowed"},
        )

        response = self.client.post(
            "/api/auth/admin/session",
            headers={"Authorization": "Bearer verified-clerk-token"},
        )

        assert response.status_code == 200
        app_token = decode_token(response.json()["access_token"])
        assert app_token["sub"] == "user_allowed"
        assert app_token["role"] == "admin"
        assert app_token["auth_provider"] == "clerk"

    def test_admin_session_reports_missing_clerk_configuration(self, monkeypatch):
        monkeypatch.setenv("CLERK_ISSUER", "")
        monkeypatch.setenv("CLERK_JWKS_URL", "")
        monkeypatch.setenv("CLERK_ADMIN_USER_ID", "")

        response = self.client.post("/api/auth/admin/session")

        assert response.status_code == 503
        assert "not configured" in response.json()["detail"]

    def test_unallowlisted_clerk_user_is_denied(self, monkeypatch):
        monkeypatch.setenv("CLERK_ISSUER", "https://clerk.example")
        monkeypatch.setenv("CLERK_JWKS_URL", "https://clerk.example/.well-known/jwks.json")
        monkeypatch.setenv("CLERK_ADMIN_USER_ID", "user_allowed")
        monkeypatch.setenv("FRONTEND_ORIGINS", "https://station.example")
        monkeypatch.setattr(
            "app.main.verify_clerk_session_token",
            lambda *_args, **_kwargs: {"sub": "user_other"},
        )

        response = self.client.post(
            "/api/auth/admin/session",
            headers={"Authorization": "Bearer verified-clerk-token"},
        )

        assert response.status_code == 403

    def test_clerk_admin_token_does_not_query_user_database(self, monkeypatch):
        monkeypatch.setenv("CLERK_ADMIN_USER_ID", "user_allowed")
        db = Mock()

        principal = user_from_header(
            f"Bearer {create_clerk_admin_token('user_allowed')}",
            db,
        )

        assert principal.role == "admin"
        assert principal.auth_provider == "clerk"
        db.get.assert_not_called()

    def test_production_rejects_legacy_database_admin_auth_but_keeps_player_login(self, monkeypatch):
        monkeypatch.setattr("app.main.APP_ENV", "production")
        legacy_admin = self.client.post(
            "/api/auth/login",
            json={"email": "legacy-admin@example.com", "password": "legacy-admin-password"},
        )
        player = self.client.post(
            "/api/auth/login",
            json={"email": "player@example.com", "password": "player-password"},
        )
        with self.Session() as db:
            admin_id = db.scalar(
                select(models.User.id).where(models.User.email == "legacy-admin@example.com")
            )
        legacy_admin_session = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {create_token(admin_id, 'admin')}"},
        )

        assert legacy_admin.status_code == 403
        assert player.status_code == 200
        assert player.json()["user"]["role"] == "player"
        assert legacy_admin_session.status_code == 401
