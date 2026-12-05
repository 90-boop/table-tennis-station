import asyncio
import io
import itertools
import json
import unittest
from datetime import date, timedelta
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from PIL import Image

from app import models
from app.database import Base, get_db
from app.fixture_ai import recommend_seed_order
from app.main import app
from app.profile_media import save_profile_photo
from app.security import create_token, hash_password, verify_password
from app.tournament_fixtures import (
    advance_elimination_winner,
    build_round_robin,
    build_single_elimination,
)


class PlayerFeatureTests(unittest.TestCase):
    def setUp(self) -> None:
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
        self.users: dict[str, tuple[models.User, models.Player | None]] = {}
        self._create_account("Administrator", "admin")
        self._create_account("Player One", "player")
        self._create_account("Player Two", "player")
        self._create_account("Player Three", "player")

    def tearDown(self) -> None:
        app.dependency_overrides.pop(get_db, None)
        self.engine.dispose()

    def _create_account(self, name: str, role: str) -> None:
        with self.Session() as db:
            user = models.User(full_name=name, email=f"{name.lower().replace(' ', '.')}@example.test", password_hash="test", role=role)
            db.add(user)
            db.flush()
            player = None
            if role == "player":
                player = models.Player(user_id=user.id, full_name=name, email=user.email, category="Open")
                db.add(player)
            db.commit()
            db.refresh(user)
            if player:
                db.refresh(player)
            self.users[name] = (user, player)

    def _auth(self, name: str) -> dict[str, str]:
        user = self.users[name][0]
        return {"Authorization": f"Bearer {create_token(user.id, user.role)}"}

    def test_public_player_list_hides_private_fields_from_non_admins(self) -> None:
        public_player = self.users["Player One"][1]
        public_response = self.client.get("/api/players", params={"q": "Player One"})
        self.assertEqual(public_response.status_code, 200)
        public_profile = public_response.json()[0]
        self.assertEqual(public_profile["id"], public_player.id)
        self.assertNotIn("email", public_profile)
        self.assertNotIn("phone", public_profile)
        self.assertNotIn("date_of_birth", public_profile)
        self.assertNotIn("user_id", public_profile)

        player_response = self.client.get(
            "/api/players",
            params={"q": "Player One"},
            headers=self._auth("Player Two"),
        )
        self.assertEqual(player_response.status_code, 200)
        self.assertNotIn("email", player_response.json()[0])

        admin_response = self.client.get(
            "/api/players",
            params={"q": "Player One"},
            headers=self._auth("Administrator"),
        )
        self.assertEqual(admin_response.status_code, 200)
        self.assertEqual(admin_response.json()[0]["email"], public_player.email)

    def _tournament(self, db, fixture_format: str = "single_elimination") -> models.Tournament:
        start = date.today() + timedelta(days=14)
        tournament = models.Tournament(
            name="Open Singles",
            category="Singles",
            fixture_format=fixture_format,
            age_group="Open",
            venue="Main Hall",
            start_date=start,
            end_date=start,
            status="Upcoming",
            description="",
        )
        db.add(tournament)
        db.flush()
        return tournament

    def test_admin_can_update_email_and_password_with_current_password(self) -> None:
        admin_id = self.users["Administrator"][0].id
        with self.Session() as db:
            admin = db.get(models.User, admin_id)
            admin.password_hash = hash_password("existing-admin-password")
            db.commit()

        response = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Administrator"),
            json={
                "current_password": "existing-admin-password",
                "email": "new-admin@example.com",
                "new_password": "fresh-admin-password-2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "new-admin@example.com")
        with self.Session() as db:
            admin = db.get(models.User, admin_id)
            self.assertEqual(admin.email, "new-admin@example.com")
            self.assertTrue(verify_password("fresh-admin-password-2026", admin.password_hash))

        password_only = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Administrator"),
            json={
                "current_password": "fresh-admin-password-2026",
                "new_password": "another-admin-password-2026",
            },
        )
        self.assertEqual(password_only.status_code, 200)

        no_change = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Administrator"),
            json={"current_password": "another-admin-password-2026"},
        )
        self.assertEqual(no_change.status_code, 400)

        login = self.client.post(
            "/api/auth/login",
            json={"email": "new-admin@example.com", "password": "another-admin-password-2026"},
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["user"]["role"], "admin")

    def test_admin_credential_update_requires_owner_and_current_password(self) -> None:
        admin_id = self.users["Administrator"][0].id
        with self.Session() as db:
            admin = db.get(models.User, admin_id)
            admin.password_hash = hash_password("existing-admin-password")
            db.commit()

        invalid_password = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Administrator"),
            json={"current_password": "incorrect-password", "email": "changed@example.com"},
        )
        self.assertEqual(invalid_password.status_code, 401)

        player_request = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Player One"),
            json={"current_password": "anything", "email": "changed@example.com"},
        )
        self.assertEqual(player_request.status_code, 403)

        with self.Session() as db:
            db.add(models.User(
                full_name="Email Collision",
                email="collision@example.com",
                password_hash="test",
                role="player",
            ))
            db.commit()
        duplicate_email = self.client.put(
            "/api/auth/admin/credentials",
            headers=self._auth("Administrator"),
            json={"current_password": "existing-admin-password", "email": "collision@example.com"},
        )
        self.assertEqual(duplicate_email.status_code, 409)

        with self.Session() as db:
            admin = db.get(models.User, admin_id)
            self.assertEqual(admin.email, "administrator@example.test")
            self.assertTrue(verify_password("existing-admin-password", admin.password_hash))

    def test_self_assessment_owner_write_admin_read_and_other_player_denied(self) -> None:
        player = self.users["Player One"][1]
        response = self.client.put(
            "/api/performance/self",
            headers=self._auth("Player One"),
            json={"strengths": "Fast counter-attack", "improvements": "Footwork recovery"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["strengths"], "Fast counter-attack")

        owner_view = self.client.get("/api/performance", headers=self._auth("Player One"))
        self.assertEqual(owner_view.status_code, 200)
        self.assertEqual(owner_view.json()["self_assessment"]["improvements"], "Footwork recovery")

        admin_view = self.client.get(
            f"/api/performance?player_id={player.id}",
            headers=self._auth("Administrator"),
        )
        self.assertEqual(admin_view.status_code, 200)
        self.assertEqual(admin_view.json()["self_assessment"]["strengths"], "Fast counter-attack")

        other_player_view = self.client.get(
            f"/api/performance?player_id={player.id}",
            headers=self._auth("Player Two"),
        )
        self.assertEqual(other_player_view.status_code, 403)
        admin_write = self.client.put(
            "/api/performance/self",
            headers=self._auth("Administrator"),
            json={"strengths": "not allowed", "improvements": ""},
        )
        self.assertEqual(admin_write.status_code, 403)

    def test_registered_players_can_join_admin_published_doubles_and_team_events(self) -> None:
        for category in ("Doubles", "Team"):
            with self.Session() as db:
                tournament = self._tournament(db)
                tournament.category = category
                db.commit()
                tournament_id = tournament.id

            for name in ("Player One", "Player Two"):
                response = self.client.post(
                    f"/api/tournaments/{tournament_id}/register",
                    headers=self._auth(name),
                )
                self.assertEqual(response.status_code, 200)

            listing = self.client.get("/api/tournaments", headers=self._auth("Player One"))
            event = next(item for item in listing.json() if item["id"] == tournament_id)
            self.assertEqual(event["entry_count"], 2)
            self.assertTrue(event["is_registered"])
            self.assertTrue(event["registration_open"])

            withdrawal = self.client.delete(
                f"/api/tournaments/{tournament_id}/register",
                headers=self._auth("Player One"),
            )
            self.assertEqual(withdrawal.status_code, 200)

    def test_private_profile_photo_upload_and_owner_only_read(self) -> None:
        player = self.users["Player One"][1]
        image_bytes = io.BytesIO()
        Image.new("RGB", (40, 30), color="red").save(image_bytes, format="PNG")
        image_bytes.seek(0)
        with TemporaryDirectory() as directory:
            with patch("app.profile_media.PROFILE_PHOTO_DIRECTORY", Path(directory)):
                upload = self.client.put(
                    "/api/player/profile/photo",
                    headers=self._auth("Player One"),
                    files={"file": ("profile.png", image_bytes.getvalue(), "image/png")},
                )
                self.assertEqual(upload.status_code, 200)
                self.assertEqual(upload.json()["content_type"], "image/webp")

                owner_photo = self.client.get(
                    "/api/player/profile/photo",
                    headers=self._auth("Player One"),
                )
                self.assertEqual(owner_photo.status_code, 200)
                self.assertEqual(owner_photo.headers["content-type"], "image/webp")

                another_player = self.client.get(
                    "/api/player/profile/photo",
                    headers=self._auth("Player Two"),
                )
                self.assertEqual(another_player.status_code, 404)

                admin = self.client.get(
                    "/api/player/profile/photo",
                    headers=self._auth("Administrator"),
                )
                self.assertEqual(admin.status_code, 403)

                deleted = self.client.delete(
                    "/api/player/profile/photo",
                    headers=self._auth("Player One"),
                )
                self.assertEqual(deleted.status_code, 200)
                self.assertFalse((Path(directory) / f"{player.id}.webp").exists())

    def test_profile_photo_rejects_oversized_and_invalid_images(self) -> None:
        with self.assertRaises(HTTPException) as too_large:
            save_profile_photo(42, b"x" * (5 * 1024 * 1024 + 1))
        self.assertEqual(too_large.exception.status_code, 413)

        with self.assertRaises(HTTPException) as invalid:
            save_profile_photo(42, b"not an image")
        self.assertEqual(invalid.exception.status_code, 400)

    def test_openai_response_validation_and_request_privacy(self) -> None:
        requests = []

        class FakeResponse:
            is_error = False

            def __init__(self, seed_order: list[str]):
                self.seed_order = seed_order

            def json(self):
                return {
                    "status": "completed",
                    "output": [{
                        "type": "message",
                        "content": [{
                            "type": "output_text",
                            "text": json.dumps({"seed_order": self.seed_order}),
                        }],
                    }],
                }

        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

            async def post(self, url, headers, json):
                requests.append(json)
                return FakeResponse(["entrant_2", "entrant_1"])

        entrants = [
            {"ref": "entrant_1", "rank": 3, "ranking_points": 10, "player_category": "Open"},
            {"ref": "entrant_2", "rank": 7, "ranking_points": 0, "player_category": "Junior"},
        ]
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            with patch("app.fixture_ai.httpx.AsyncClient", FakeClient):
                result = asyncio.run(recommend_seed_order(entrants))
        self.assertEqual(result, ["entrant_2", "entrant_1"])
        self.assertFalse(requests[0]["store"])
        self.assertNotIn("Player One", requests[0]["input"])

        class InvalidOrderClient(FakeClient):
            async def post(self, url, headers, json):
                return FakeResponse(["entrant_1", "entrant_1"])

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            with patch("app.fixture_ai.httpx.AsyncClient", InvalidOrderClient):
                with self.assertRaises(HTTPException) as invalid_order:
                    asyncio.run(recommend_seed_order(entrants))
        self.assertEqual(invalid_order.exception.status_code, 502)

    def test_ai_failure_is_atomic_and_seed_request_contains_no_identity(self) -> None:
        with self.Session() as db:
            tournament = self._tournament(db)
            db.commit()
            tournament_id = tournament.id

        for name in ("Player One", "Player Two"):
            response = self.client.post(
                f"/api/tournaments/{tournament_id}/register",
                headers=self._auth(name),
            )
            self.assertEqual(response.status_code, 200)

        with patch("app.main.recommend_seed_order", new=AsyncMock(side_effect=HTTPException(502, "mock failure"))):
            failed = self.client.post(
                f"/api/tournaments/{tournament_id}/fixtures/generate",
                headers=self._auth("Administrator"),
            )
        self.assertEqual(failed.status_code, 502)
        with self.Session() as db:
            self.assertEqual(db.scalar(select(models.TournamentFixture.id)), None)
            self.assertEqual(db.scalar(select(models.Match.id)), None)

        with patch("app.main.recommend_seed_order", new=AsyncMock(return_value=["entrant_2", "entrant_1"])) as mock_ai:
            generated = self.client.post(
                f"/api/tournaments/{tournament_id}/fixtures/generate",
                headers=self._auth("Administrator"),
            )
        self.assertEqual(generated.status_code, 200)
        sent_entrants = mock_ai.await_args.args[0]
        serialized = repr(sent_entrants)
        for private_value in ("Player One", "Player Two", "example.test", "Fast counter-attack"):
            self.assertNotIn(private_value, serialized)
        self.assertEqual(generated.json()["seed_order"][0]["player_name"], "Player Two")

        with patch("app.main.recommend_seed_order", new=AsyncMock(side_effect=HTTPException(502, "mock failure"))):
            failed_regeneration = self.client.post(
                f"/api/tournaments/{tournament_id}/fixtures/generate",
                headers=self._auth("Administrator"),
            )
        self.assertEqual(failed_regeneration.status_code, 502)
        preserved = self.client.get(f"/api/tournaments/{tournament_id}/fixtures")
        self.assertEqual(preserved.json()["seed_order"][0]["player_name"], "Player Two")

        with patch("app.main.recommend_seed_order", new=AsyncMock(return_value=["entrant_1", "entrant_2"])):
            regenerated = self.client.post(
                f"/api/tournaments/{tournament_id}/fixtures/generate",
                headers=self._auth("Administrator"),
            )
        self.assertEqual(regenerated.status_code, 200)
        self.assertEqual(regenerated.json()["seed_order"][0]["player_name"], "Player One")

        late_registration = self.client.post(
            f"/api/tournaments/{tournament_id}/register",
            headers=self._auth("Player Three"),
        )
        self.assertEqual(late_registration.status_code, 409)

        with self.Session() as db:
            match = db.scalar(select(models.Match).where(models.Match.tournament_id == tournament_id))
            match_id = match.id
        self.assertEqual(
            self.client.patch(
                f"/api/matches/{match_id}",
                headers=self._auth("Administrator"),
                json={"status": "Live"},
            ).status_code,
            200,
        )
        with patch("app.main.recommend_seed_order", new=AsyncMock(return_value=["entrant_1", "entrant_2"])):
            blocked_regeneration = self.client.post(
                f"/api/tournaments/{tournament_id}/fixtures/generate",
                headers=self._auth("Administrator"),
            )
        self.assertEqual(blocked_regeneration.status_code, 409)

    def test_round_robin_pairs_each_player_once_and_knockout_byes_advance(self) -> None:
        with self.Session() as db:
            round_robin = self._tournament(db, "round_robin")
            players = [
                models.Player(full_name=f"Entrant {index}", category="Open")
                for index in range(1, 6)
            ]
            db.add_all(players)
            db.flush()
            build_round_robin(db, round_robin, [player.id for player in players])
            db.flush()
            pairs = {
                frozenset((match.player_a, match.player_b))
                for match in db.scalars(select(models.Match).where(
                    models.Match.tournament_id == round_robin.id
                )).all()
            }
            self.assertEqual(len(pairs), 10)
            self.assertEqual(len(pairs), len(list(itertools.combinations(players, 2))))

            knockout = self._tournament(db)
            build_single_elimination(db, knockout, [player.id for player in players])
            db.flush()
            initial_round_match = db.scalar(
                select(models.Match)
                .join(models.TournamentFixture, models.Match.fixture_id == models.TournamentFixture.id)
                .where(
                    models.TournamentFixture.tournament_id == knockout.id,
                    models.TournamentFixture.round_number == 1,
                )
            )
            self.assertIsNotNone(
                initial_round_match,
                [
                    (match.id, match.tournament_id, match.fixture_id)
                    for match in db.scalars(select(models.Match)).all()
                ],
            )
            first_fixture = db.get(models.TournamentFixture, initial_round_match.fixture_id)
            initial_round_match.status = "Completed"
            initial_round_match.score_a = 11
            initial_round_match.score_b = 7
            initial_round_match.winner = initial_round_match.player_a
            advance_elimination_winner(db, first_fixture, first_fixture.player_a_id)
            db.flush()

            semifinals = db.scalars(
                select(models.Match)
                .join(models.TournamentFixture, models.Match.fixture_id == models.TournamentFixture.id)
                .where(
                    models.TournamentFixture.tournament_id == knockout.id,
                    models.TournamentFixture.round_number == 2,
                )
            ).all()
            self.assertEqual(len(semifinals), 2)
            for semifinal in semifinals:
                fixture = db.get(models.TournamentFixture, semifinal.fixture_id)
                semifinal.status = "Completed"
                semifinal.score_a = 11
                semifinal.score_b = 8
                semifinal.winner = semifinal.player_a
                advance_elimination_winner(db, fixture, fixture.player_a_id)
            db.flush()
            final_fixture = db.scalar(select(models.TournamentFixture).where(
                models.TournamentFixture.tournament_id == knockout.id,
                models.TournamentFixture.round_number == 3,
            ))
            final_match = db.scalar(select(models.Match).where(models.Match.fixture_id == final_fixture.id))
            self.assertIsNotNone(final_match)
            self.assertIsNotNone(final_fixture.player_a_id)
            self.assertIsNotNone(final_fixture.player_b_id)


if __name__ == "__main__":
    unittest.main()
