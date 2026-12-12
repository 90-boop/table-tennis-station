from datetime import date, datetime, timedelta
from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import secrets
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Header, Response, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from .security import (
    APP_ENV,
    DUMMY_PASSWORD_HASH,
    admin_credential_version,
    create_environment_admin_token,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from .database import engine, get_db
from . import models, schemas
from .fixture_ai import recommend_seed_order
from .profile_media import MAX_PROFILE_PHOTO_BYTES, profile_photo_path, save_profile_photo
from .email_delivery import action_url, require_email_delivery, send_action_email
from .tournament_fixtures import (
    advance_elimination_winner,
    build_round_robin,
    build_single_elimination,
    fixture_response,
)
from urllib.parse import urlsplit

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

API_VERSION = "4.1.0"

app = FastAPI(
    title="Table Tennis Station API",
    version=API_VERSION,
    description="Table Tennis Station club and tournament management API.",
    docs_url=None if APP_ENV == "production" else "/docs",
    redoc_url=None if APP_ENV == "production" else "/redoc",
    openapi_url=None if APP_ENV == "production" else "/openapi.json",
)

def frontend_origins() -> list[str]:
    configured = os.getenv("FRONTEND_ORIGINS", os.getenv("FRONTEND_ORIGIN", "")).strip()
    if not configured and APP_ENV == "production":
        raise RuntimeError("Production requires FRONTEND_ORIGINS with the exact HTTPS frontend origin.")
    origins = [origin.strip().rstrip("/") for origin in configured.split(",") if origin.strip()]
    if APP_ENV != "production":
        origins.extend(["http://localhost:3000", "http://127.0.0.1:3000"])
    origins = list(dict.fromkeys(origins))
    for origin in origins:
        parsed = urlsplit(origin)
        if origin == "*" or parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
            raise RuntimeError("FRONTEND_ORIGINS must contain exact origins without paths or wildcards.")
        if APP_ENV == "production" and parsed.scheme != "https":
            raise RuntimeError("Production FRONTEND_ORIGINS entries must use HTTPS.")
    return origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

@dataclass(frozen=True)
class EnvironmentAdminPrincipal:
    id: int = 0
    full_name: str = "Station Administrator"
    email: str = ""
    role: str = "admin"
    auth_provider: str = "environment"


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if APP_ENV == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response

def user_from_header(authorization: str | None, db: Session):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please sign in.")
    payload = decode_token(authorization[7:])
    if not payload:
        raise HTTPException(401, "Session expired. Please sign in again.")
    if payload.get("auth_provider") == "environment":
        admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if (
            payload.get("role") != "admin"
            or payload.get("sub") != "environment-admin"
            or not admin_email
            or not 12 <= len(admin_password) <= 128
            or payload.get("credential_version")
            != admin_credential_version(admin_email, admin_password)
        ):
            raise HTTPException(401, "Administrator session is no longer authorized.")
        return EnvironmentAdminPrincipal(
            full_name=os.getenv("ADMIN_NAME", "Station Administrator").strip() or "Station Administrator",
            email=admin_email,
        )
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(401, "The session token is invalid.") from error
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(401, "Account not found.")
    if payload.get("sv", 0) != user.session_version:
        raise HTTPException(401, "This session has ended. Please sign in again.")
    if user.role == "admin":
        raise HTTPException(401, "Database administrator sessions are no longer supported.")
    return user

def admin_required(authorization: str | None, db: Session):
    user = user_from_header(authorization, db)
    if user.role != "admin":
        raise HTTPException(403, "Administrator permission required.")
    return user

def serialize(obj):
    data = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in data.items()}

def serialize_public_player(player: models.Player) -> dict:
    return {
        "id": player.id,
        "full_name": player.full_name,
        "category": player.category,
        "club": player.club,
        "district": player.district,
        "active": player.active,
    }

@app.get("/api/health")
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise HTTPException(503, "Database is unavailable.") from error
    return {
        "status": "ok",
        "app": "Table Tennis Station",
        "database": engine.dialect.name,
        "version": API_VERSION
    }

EMAIL_ACTION_COOLDOWN = timedelta(seconds=60)
EMAIL_ACTION_LIFETIME = timedelta(minutes=30)

def _email_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def _issue_email_action(db: Session, user: models.User, purpose: str, route: str):
    now = datetime.utcnow()
    recent = db.scalar(
        select(models.EmailActionToken)
        .where(
            models.EmailActionToken.user_id == user.id,
            models.EmailActionToken.purpose == purpose,
            models.EmailActionToken.created_at > now - EMAIL_ACTION_COOLDOWN,
            models.EmailActionToken.used_at.is_(None),
        )
        .order_by(models.EmailActionToken.created_at.desc())
    )
    if recent:
        return None
    db.execute(
        delete(models.EmailActionToken).where(
            models.EmailActionToken.user_id == user.id,
            models.EmailActionToken.purpose == purpose,
        )
    )
    token = secrets.token_urlsafe(32)
    db.add(models.EmailActionToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=_email_token_hash(token),
        created_at=now,
        expires_at=now + EMAIL_ACTION_LIFETIME,
    ))
    return token

def _valid_email_action(db: Session, raw_token: str, purpose: str):
    token = db.scalar(
        select(models.EmailActionToken).where(
            models.EmailActionToken.token_hash == _email_token_hash(raw_token),
            models.EmailActionToken.purpose == purpose,
            models.EmailActionToken.used_at.is_(None),
            models.EmailActionToken.expires_at > datetime.utcnow(),
        )
        .with_for_update()
    )
    if not token:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")
    user = db.get(models.User, token.user_id)
    if not user:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")
    return token, user

def _send_email_action(user: models.User, action: str, token: str) -> str | None:
    try:
        sent = send_action_email(recipient=user.email, action=action, token=token)
    except Exception as error:
        print(f"Account email delivery failed ({type(error).__name__}).")
        if APP_ENV == "production":
            raise HTTPException(503, "The email could not be sent. Please try again shortly.") from error
        return action_url(action, token)
    if sent:
        return None
    if APP_ENV == "production":
        raise HTTPException(503, "Email delivery is not configured on the station API.")
    return action_url(action, token)

@app.post("/api/auth/register")
def register(body: schemas.RegisterIn, db: Session = Depends(get_db)):
    if not body.accept_terms:
        raise HTTPException(400, "You must accept the Terms and Conditions and Privacy Policy.")
    if APP_ENV == "production":
        try:
            require_email_delivery()
        except RuntimeError as error:
            raise HTTPException(503, str(error)) from error
    email = body.email.lower().strip()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(409, "An account with this email already exists.")
    user = models.User(full_name=body.full_name.strip(), email=email,
                       password_hash=hash_password(body.password), role="player", email_verified=False)
    db.add(user); db.flush()
    player = models.Player(
        user_id=user.id, full_name=user.full_name, email=email,
        phone="", date_of_birth=None, gender="", playing_hand="",
        category="Open", club="", district=""
    )
    db.add(player); db.commit(); db.refresh(user)
    token = _issue_email_action(db, user, "verify_email", "verify-email")
    db.commit()
    verification_url = _send_email_action(user, "verify-email", token) if token else None
    return {
        "message": "Check your inbox for a link to verify your email before signing in.",
        "role": user.role,
        "verification_url": verification_url,
    }

@app.post("/api/auth/login")
def login(body: schemas.LoginIn, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    user = db.scalar(select(models.User).where(models.User.email == email))
    stored_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    password_is_valid = verify_password(body.password, stored_hash)
    if not user or not password_is_valid:
        admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        if not user and email and secrets.compare_digest(email, admin_email):
            raise HTTPException(403, "This is the administrator login. Choose Admin, or register a separate player account.")
        raise HTTPException(401, "Email or password is incorrect.")
    if user.role == "admin":
        raise HTTPException(403, "Use the separate administrator sign-in.")
    if not user.email_verified:
        raise HTTPException(403, "Verify your email before signing in.")
    return {"access_token": create_token(user.id, user.role, user.session_version),
            "token_type": "bearer",
            "user": {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role,
                     "email_verified": user.email_verified}}

@app.post("/api/auth/verify-email")
def verify_email(body: schemas.EmailActionIn, db: Session = Depends(get_db)):
    action, user = _valid_email_action(db, body.token, "verify_email")
    user.email_verified = True
    action.used_at = datetime.utcnow()
    db.commit()
    return {"message": "Email verified. You can now sign in."}

@app.post("/api/auth/verification/resend")
def resend_verification(body: schemas.EmailIn, db: Session = Depends(get_db)):
    if APP_ENV == "production":
        try:
            require_email_delivery()
        except RuntimeError as error:
            raise HTTPException(503, "Email delivery is not configured on the station API.") from error
    user = db.scalar(select(models.User).where(models.User.email == body.email.lower().strip()))
    token = _issue_email_action(db, user, "verify_email", "verify-email") if user and not user.email_verified else None
    if token:
        db.commit()
        verification_url = _send_email_action(user, "verify-email", token)
    else:
        db.commit()
        verification_url = None
    return {
        "message": "If that account needs verification, a new link will be sent shortly.",
        "verification_url": verification_url,
    }

@app.post("/api/auth/password/reset/request")
def request_password_reset(body: schemas.EmailIn, db: Session = Depends(get_db)):
    if APP_ENV == "production":
        try:
            require_email_delivery()
        except RuntimeError as error:
            raise HTTPException(503, "Email delivery is not configured on the station API.") from error
    user = db.scalar(select(models.User).where(models.User.email == body.email.lower().strip()))
    token = _issue_email_action(db, user, "password_reset", "reset-password") if user and user.email_verified and user.role == "player" else None
    if token:
        db.commit()
        reset_url = _send_email_action(user, "reset-password", token)
    else:
        db.commit()
        reset_url = None
    return {"message": "If the address belongs to a verified player account, a reset link will be sent.",
            "reset_url": reset_url}

@app.post("/api/auth/password/reset")
def reset_password(body: schemas.PasswordResetIn, db: Session = Depends(get_db)):
    action, user = _valid_email_action(db, body.token, "password_reset")
    if user.role != "player" or not user.email_verified:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")
    user.password_hash = hash_password(body.new_password)
    user.session_version += 1
    action.used_at = datetime.utcnow()
    db.execute(delete(models.EmailActionToken).where(
        models.EmailActionToken.user_id == user.id,
        models.EmailActionToken.id != action.id,
    ))
    db.commit()
    return {"message": "Password updated. Sign in with your new password."}

@app.post("/api/auth/password/change")
def change_password(body: schemas.PasswordChangeIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player account access required.")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    user.session_version += 1
    db.commit()
    return {
        "message": "Password updated. Other signed-in sessions have been ended.",
        "access_token": create_token(user.id, user.role, user.session_version),
        "user": {"id": user.id, "full_name": user.full_name, "email": user.email,
                 "role": user.role, "email_verified": user.email_verified},
    }

@app.post("/api/auth/admin/login")
def admin_login(body: schemas.LoginIn):
    admin_name = os.getenv("ADMIN_NAME", "Station Administrator").strip() or "Station Administrator"
    admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if not admin_email or not 12 <= len(admin_password) <= 128:
        raise HTTPException(
            503,
            "Administrator credentials are not configured. Set ADMIN_EMAIL and ADMIN_PASSWORD in the API environment.",
        )

    email_matches = secrets.compare_digest(
        body.email.lower().strip().encode("utf-8"),
        admin_email.encode("utf-8"),
    )
    password_matches = secrets.compare_digest(
        body.password.encode("utf-8"),
        admin_password.encode("utf-8"),
    )
    if not email_matches or not password_matches:
        raise HTTPException(401, "Email or password is incorrect.")

    return {
        "access_token": create_environment_admin_token(admin_email, admin_password),
        "token_type": "bearer",
        "user": {
            "id": 0,
            "full_name": admin_name,
            "email": admin_email,
            "role": "admin",
            "auth_provider": "environment",
        },
    }

@app.get("/api/auth/me")
def me(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    player = None if user.role == "admin" else db.scalar(
        select(models.Player).where(models.Player.user_id == user.id)
    )
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role,
            "player_id": player.id if player else None}

@app.put("/api/auth/admin/credentials")
def update_admin_credentials():
    raise HTTPException(
        410,
        "Set ADMIN_EMAIL and ADMIN_PASSWORD in the API environment; do not store them in the database or source code.",
    )

@app.get("/api/player/profile")
def get_my_player_profile(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player profile access required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    return {
        "full_name": user.full_name,
        "email": user.email,
        "email_verified": user.email_verified,
        "phone": player.phone,
        "date_of_birth": player.date_of_birth.isoformat() if player.date_of_birth else "",
        "gender": player.gender,
        "playing_hand": player.playing_hand,
        "category": player.category,
        "club": player.club,
        "district": player.district,
    }

@app.patch("/api/player/profile")
def update_my_player_profile(body: schemas.PlayerProfileUpdateIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player profile access required.")
    if len(body.full_name.strip()) < 2:
        raise HTTPException(422, "Enter a name with at least two characters.")
    if body.date_of_birth and body.date_of_birth > date.today():
        raise HTTPException(422, "Date of birth cannot be in the future.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    user.full_name = body.full_name.strip()
    player.full_name = user.full_name
    player.phone = body.phone.strip()
    player.date_of_birth = body.date_of_birth
    player.gender = body.gender.strip()
    player.playing_hand = body.playing_hand.strip()
    player.category = body.category.strip() or "Open"
    player.club = body.club.strip()
    player.district = body.district.strip()
    db.commit()
    return get_my_player_profile(authorization, db)

@app.get("/api/player/profile/photo")
def get_my_profile_photo(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player profile access required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    photo = profile_photo_path(player.id)
    if not photo.is_file():
        raise HTTPException(404, "No profile photo has been uploaded.")
    return FileResponse(photo, media_type="image/webp", headers={"Cache-Control": "private, no-store"})

@app.put("/api/player/profile/photo")
async def upload_my_profile_photo(
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player profile access required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    try:
        content = await file.read(MAX_PROFILE_PHOTO_BYTES + 1)
    finally:
        await file.close()
    photo = save_profile_photo(player.id, content)
    return {"message": "Profile photo updated.", "content_type": "image/webp", "size": photo.stat().st_size}

@app.delete("/api/player/profile/photo")
def delete_my_profile_photo(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player profile access required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    profile_photo_path(player.id).unlink(missing_ok=True)
    return {"message": "Profile photo removed."}

@app.get("/api/players")
def list_players(
    q: str = "",
    limit: int = 100,
    offset: int = 0,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    query = select(models.Player).where(models.Player.active == True)
    if q:
        query = query.where(models.Player.full_name.ilike(f"%{q}%"))
    players = db.scalars(query.order_by(models.Player.full_name).offset(offset).limit(limit)).all()
    user = user_from_header(authorization, db) if authorization else None
    if user and user.role == "admin":
        return [serialize(player) for player in players]
    return [serialize_public_player(player) for player in players]

@app.post("/api/players")
def add_player(body: schemas.PlayerIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    player = models.Player(**body.model_dump())
    db.add(player); db.commit(); db.refresh(player)
    return serialize(player)

@app.get("/api/performance")
def player_performance(
    response: Response,
    player_id: int | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    response.headers["Cache-Control"] = "private, no-store"
    user = user_from_header(authorization, db)
    if user.role == "admin":
        if player_id is None:
            raise HTTPException(400, "Select a player to view performance.")
        player = db.get(models.Player, player_id)
    else:
        player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
        if player_id is not None and (player is None or player.id != player_id):
            raise HTTPException(403, "Players can only view their own performance.")
    if not player:
        raise HTTPException(404, "Player profile not found.")

    played = wins = points_scored = points_conceded = 0
    completed_singles = db.scalars(select(models.Match).where(
        models.Match.status == "Completed",
        models.Match.category == "Singles"
    )).all()
    for match in completed_singles:
        if match.player_a == player.full_name:
            scored, conceded = match.score_a, match.score_b
        elif match.player_b == player.full_name:
            scored, conceded = match.score_b, match.score_a
        else:
            continue
        played += 1
        points_scored += scored
        points_conceded += conceded
        if match.winner == player.full_name:
            wins += 1

    ratings = db.scalar(select(models.PlayerSkillRating).where(
        models.PlayerSkillRating.player_id == player.id
    ))
    self_assessment = db.scalar(select(models.PlayerSelfAssessment).where(
        models.PlayerSelfAssessment.player_id == player.id
    ))
    return {
        "player": {"id": player.id, "full_name": player.full_name, "category": player.category},
        "match_results": {
            "matches_played": played,
            "wins": wins,
            "losses": played - wins,
            "win_rate": round(wins / played * 100, 1) if played else 0,
            "points_scored": points_scored,
            "points_conceded": points_conceded,
            "average_points_scored": round(points_scored / played, 1) if played else 0,
            "average_points_conceded": round(points_conceded / played, 1) if played else 0
        },
        "skill_ratings": serialize(ratings) if ratings else None,
        "self_assessment": serialize(self_assessment) if self_assessment else None,
    }

@app.put("/api/performance/self")
def update_self_assessment(
    body: schemas.SelfAssessmentIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Only players can edit their own self-assessment.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    assessment = db.scalar(select(models.PlayerSelfAssessment).where(
        models.PlayerSelfAssessment.player_id == player.id
    ))
    strengths = body.strengths.strip()
    improvements = body.improvements.strip()
    if not strengths and not improvements:
        if assessment:
            db.delete(assessment)
            db.commit()
        return {"strengths": "", "improvements": "", "updated_at": None}
    if not assessment:
        assessment = models.PlayerSelfAssessment(player_id=player.id)
        db.add(assessment)
    assessment.strengths = strengths
    assessment.improvements = improvements
    db.commit()
    db.refresh(assessment)
    return serialize(assessment)

@app.put("/api/players/{player_id}/skill-ratings")
def update_player_skill_ratings(
    player_id: int,
    body: schemas.SkillRatingsIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    admin_required(authorization, db)
    player = db.get(models.Player, player_id)
    if not player:
        raise HTTPException(404, "Player profile not found.")
    ratings = db.scalar(select(models.PlayerSkillRating).where(
        models.PlayerSkillRating.player_id == player_id
    ))
    if not ratings:
        ratings = models.PlayerSkillRating(player_id=player_id, **body.model_dump())
        db.add(ratings)
    else:
        for field, value in body.model_dump().items():
            setattr(ratings, field, value)
    db.commit()
    db.refresh(ratings)
    return serialize(ratings)

@app.get("/api/tournaments")
def list_tournaments(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    tournaments = db.scalars(select(models.Tournament).order_by(models.Tournament.start_date)).all()
    if not tournaments:
        return []
    tournament_ids = [tournament.id for tournament in tournaments]
    entry_counts = dict(db.execute(
        select(models.TournamentEntry.tournament_id, func.count(models.TournamentEntry.id))
        .where(models.TournamentEntry.tournament_id.in_(tournament_ids))
        .group_by(models.TournamentEntry.tournament_id)
    ).all())
    fixture_tournament_ids = set(db.scalars(select(models.TournamentFixture.tournament_id).where(
        models.TournamentFixture.tournament_id.in_(tournament_ids)
    ).distinct()).all())
    registered_tournament_ids: set[int] = set()
    if authorization:
        user = user_from_header(authorization, db)
        if user.role == "player":
            player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
            if player:
                registered_tournament_ids = set(db.scalars(select(models.TournamentEntry.tournament_id).where(
                    models.TournamentEntry.player_id == player.id
                )).all())
    return [
        {
            **serialize(tournament),
            "entry_count": entry_counts.get(tournament.id, 0),
            "is_registered": tournament.id in registered_tournament_ids,
            "fixtures_generated": tournament.id in fixture_tournament_ids,
            "registration_open": (
                tournament.status == "Upcoming"
                and tournament.start_date > date.today()
                and tournament.id not in fixture_tournament_ids
            ),
        }
        for tournament in tournaments
    ]

@app.post("/api/tournaments")
def add_tournament(body: schemas.TournamentIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    if body.end_date < body.start_date:
        raise HTTPException(400, "End date cannot be before start date.")
    item = models.Tournament(**body.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return serialize(item)

@app.post("/api/tournaments/{tournament_id}/register")
def register_for_tournament(
    tournament_id: int,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player registration is required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    tournament = db.scalar(select(models.Tournament).where(
        models.Tournament.id == tournament_id
    ).with_for_update())
    if not player:
        raise HTTPException(404, "Player profile not found.")
    if not tournament:
        raise HTTPException(404, "Tournament not found.")
    existing_entry = db.scalar(select(models.TournamentEntry).where(
        models.TournamentEntry.tournament_id == tournament_id,
        models.TournamentEntry.player_id == player.id,
    ))
    if existing_entry:
        return {"registered": True, "message": "You are already registered."}
    if tournament.start_date <= date.today() or tournament.status != "Upcoming":
        raise HTTPException(409, "Registration is closed for this tournament.")
    if db.scalar(select(models.TournamentFixture.id).where(
        models.TournamentFixture.tournament_id == tournament_id
    )):
        raise HTTPException(409, "Registration is closed because fixtures have been generated.")
    entry_count = db.scalar(select(func.count(models.TournamentEntry.id)).where(
        models.TournamentEntry.tournament_id == tournament_id
    ))
    if tournament.category == "Singles" and entry_count >= 64:
        raise HTTPException(409, "This tournament has reached the 64-player registration limit.")
    db.add(models.TournamentEntry(tournament_id=tournament_id, player_id=player.id))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Your tournament registration could not be saved. Refresh and try again.") from error
    return {"registered": True, "message": "Tournament registration saved."}

@app.delete("/api/tournaments/{tournament_id}/register")
def withdraw_from_tournament(
    tournament_id: int,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    user = user_from_header(authorization, db)
    if user.role != "player":
        raise HTTPException(403, "Player registration is required.")
    player = db.scalar(select(models.Player).where(models.Player.user_id == user.id))
    if not player:
        raise HTTPException(404, "Player profile not found.")
    tournament = db.scalar(select(models.Tournament).where(
        models.Tournament.id == tournament_id
    ).with_for_update())
    if not tournament:
        raise HTTPException(404, "Tournament not found.")
    if tournament.start_date <= date.today() or tournament.status != "Upcoming":
        raise HTTPException(409, "Registration cannot be changed after the tournament starts.")
    entry = db.scalar(select(models.TournamentEntry).where(
        models.TournamentEntry.tournament_id == tournament_id,
        models.TournamentEntry.player_id == player.id,
    ))
    if not entry:
        raise HTTPException(404, "Tournament registration not found.")
    if db.scalar(select(models.TournamentFixture.id).where(
        models.TournamentFixture.tournament_id == tournament_id
    )):
        raise HTTPException(409, "Registration cannot be changed after fixtures are generated.")
    db.delete(entry)
    db.commit()
    return {"registered": False, "message": "Tournament registration withdrawn."}

@app.get("/api/tournaments/{tournament_id}/fixtures")
def get_tournament_fixtures(tournament_id: int, db: Session = Depends(get_db)):
    tournament = db.get(models.Tournament, tournament_id)
    if not tournament:
        raise HTTPException(404, "Tournament not found.")
    return fixture_response(db, tournament)

@app.post("/api/tournaments/{tournament_id}/fixtures/generate")
async def generate_tournament_fixtures(
    tournament_id: int,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    admin_required(authorization, db)
    tournament = db.get(models.Tournament, tournament_id)
    if not tournament:
        raise HTTPException(404, "Tournament not found.")
    if tournament.status != "Upcoming":
        raise HTTPException(409, "Fixtures can only be generated for an upcoming tournament.")
    if tournament.category != "Singles":
        raise HTTPException(400, "AI fixtures currently support singles tournaments. Doubles and team entries need pair registration.")
    entries = db.execute(
        select(models.TournamentEntry, models.Player)
        .join(models.Player, models.Player.id == models.TournamentEntry.player_id)
        .where(models.TournamentEntry.tournament_id == tournament_id)
        .order_by(models.TournamentEntry.created_at, models.TournamentEntry.id)
    ).all()
    if len(entries) < 2:
        raise HTTPException(400, "At least two registered players are required to generate fixtures.")
    if len(entries) > 64:
        raise HTTPException(400, "AI fixtures support up to 64 registered entrants per tournament.")

    existing_matches = db.scalars(select(models.Match).where(
        models.Match.tournament_id == tournament_id
    )).all()
    if any(match.fixture_id is None for match in existing_matches):
        raise HTTPException(409, "Remove manually scheduled matches before generating AI fixtures.")
    if any(match.status != "Scheduled" for match in existing_matches):
        raise HTTPException(409, "Fixtures can only be regenerated before any match has started.")

    ranking_rows = rankings(db)
    rank_by_name = {row["player_name"]: row["rank"] for row in ranking_rows}
    points_by_name = {row["player_name"]: row["points"] for row in ranking_rows}
    entrant_refs: dict[str, int] = {}
    ai_entrants = []
    initial_player_ids = set()
    known_categories = {"Open", "Junior", "Senior", "Veteran"}
    for index, (entry, player) in enumerate(entries, start=1):
        reference = f"entrant_{index}"
        initial_player_ids.add(player.id)
        entrant_refs[reference] = player.id
        ai_entrants.append({
            "ref": reference,
            "rank": rank_by_name.get(player.full_name, len(ranking_rows) + index),
            "ranking_points": points_by_name.get(player.full_name, 0),
            "player_category": player.category if player.category in known_categories else "Other",
        })
    fixture_format = tournament.fixture_format
    db.rollback()

    seed_refs = await recommend_seed_order(ai_entrants)
    seeded_player_ids = [entrant_refs[reference] for reference in seed_refs]

    tournament = db.scalar(select(models.Tournament).where(
        models.Tournament.id == tournament_id
    ).with_for_update())
    current_entries = db.scalars(select(models.TournamentEntry).where(
        models.TournamentEntry.tournament_id == tournament_id
    )).all()
    if tournament is None or {entry.player_id for entry in current_entries} != initial_player_ids:
        raise HTTPException(409, "Tournament entrants changed during AI seeding. Refresh and try again.")
    current_matches = db.scalars(select(models.Match).where(
        models.Match.tournament_id == tournament_id
    )).all()
    if any(match.fixture_id is None for match in current_matches):
        raise HTTPException(409, "A match was added while AI fixtures were being generated. Refresh and try again.")
    if any(match.status != "Scheduled" for match in current_matches):
        raise HTTPException(409, "A match started while AI fixtures were being generated. No fixtures were changed.")
    current_fixtures = db.scalars(select(models.TournamentFixture).where(
        models.TournamentFixture.tournament_id == tournament_id
    )).all()
    if current_fixtures:
        for fixture in current_fixtures:
            fixture.source_a_fixture_id = None
            fixture.source_b_fixture_id = None
        db.flush()
        current_fixture_ids = [fixture.id for fixture in current_fixtures]
        db.execute(delete(models.Match).where(models.Match.fixture_id.in_(current_fixture_ids)))
        db.execute(delete(models.TournamentFixture).where(
            models.TournamentFixture.tournament_id == tournament_id
        ))
    seed_by_player_id = {player_id: index for index, player_id in enumerate(seeded_player_ids, start=1)}
    for entry in current_entries:
        entry.seed = seed_by_player_id[entry.player_id]
    if fixture_format == "round_robin":
        build_round_robin(db, tournament, seeded_player_ids)
    else:
        build_single_elimination(db, tournament, seeded_player_ids)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Tournament data changed while fixtures were being saved. Refresh and try again.") from error
    return fixture_response(db, tournament)

@app.get("/api/events")
def list_events(db: Session = Depends(get_db)):
    start = date.today()
    end = start + timedelta(days=365)
    return [serialize(x) for x in db.scalars(select(models.Event).where(
        models.Event.event_date >= start, models.Event.event_date <= end
    ).order_by(models.Event.event_date)).all()]

@app.post("/api/events")
def add_event(body: schemas.EventIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    item = models.Event(**body.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return serialize(item)

@app.get("/api/matches")
def list_matches(response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return [serialize(x) for x in db.scalars(select(models.Match).order_by(models.Match.id.desc())).all()]

@app.get("/api/live")
def live_matches(response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return [serialize(x) for x in db.scalars(
        select(models.Match).where(models.Match.status == "Live").order_by(models.Match.id.desc())
    ).all()]

@app.post("/api/matches")
def add_match(body: schemas.MatchIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    tournament = db.scalar(select(models.Tournament).where(
        models.Tournament.id == body.tournament_id
    ).with_for_update())
    if not tournament:
        raise HTTPException(404, "Tournament not found.")
    if db.scalar(select(models.TournamentFixture.id).where(
        models.TournamentFixture.tournament_id == body.tournament_id
    )):
        raise HTTPException(409, "Use the generated fixtures to manage matches for this tournament.")
    if body.category not in {"Singles", "Doubles"}:
        raise HTTPException(400, "Match category must be Singles or Doubles.")
    if body.status == "Completed" and body.score_a == body.score_b:
        raise HTTPException(400, "A completed table-tennis match cannot have a tied final score.")
    winner = (body.player_a if body.score_a > body.score_b else body.player_b) if body.status == "Completed" else ""
    match_data = body.model_dump()
    match_data["winner"] = winner
    item = models.Match(**match_data)
    db.add(item); db.commit(); db.refresh(item)
    return serialize(item)

@app.patch("/api/matches/{match_id}")
def update_match(match_id: int, body: schemas.MatchUpdateIn,
                 authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    tournament_id = db.scalar(select(models.Match.tournament_id).where(models.Match.id == match_id))
    if tournament_id is None:
        raise HTTPException(404, "Match not found.")
    if not db.scalar(select(models.Tournament.id).where(
        models.Tournament.id == tournament_id
    ).with_for_update()):
        raise HTTPException(404, "Tournament not found.")
    item = db.scalar(select(models.Match).where(models.Match.id == match_id).with_for_update())
    if not item:
        raise HTTPException(404, "Match not found.")
    values = body.model_dump(exclude_unset=True, exclude_none=True)
    if item.fixture_id and item.status == "Completed" and values:
        raise HTTPException(409, "Completed AI fixture results are locked to protect bracket progression.")
    for key, value in values.items():
        setattr(item, key, value)
    if item.status == "Completed":
        if item.score_a == item.score_b:
            raise HTTPException(400, "A completed match cannot have a tied final score.")
        item.winner = item.player_a if item.score_a > item.score_b else item.player_b
        if item.fixture_id:
            fixture = db.get(models.TournamentFixture, item.fixture_id)
            if not fixture:
                raise HTTPException(409, "The AI fixture linked to this match is missing.")
            winner_player_id = fixture.player_a_id if item.score_a > item.score_b else fixture.player_b_id
            if winner_player_id is None:
                raise HTTPException(409, "The winning player is missing from this fixture.")
            tournament = db.get(models.Tournament, item.tournament_id)
            if not tournament:
                raise HTTPException(409, "The tournament linked to this fixture is missing.")
            if tournament.fixture_format == "single_elimination":
                advance_elimination_winner(db, fixture, winner_player_id)
            else:
                fixture.winner_player_id = winner_player_id
                fixture.resolved = True
    else:
        item.winner = ""
    db.commit(); db.refresh(item)
    return serialize(item)

@app.get("/api/rankings")
def rankings(db: Session = Depends(get_db)):
    rule = db.scalar(select(models.RankingRule).where(models.RankingRule.active == True))
    points = rule.points_per_win if rule else 10
    totals = {}
    for match in db.scalars(select(models.Match).where(models.Match.status == "Completed")).all():
        if match.winner:
            totals[match.winner] = totals.get(match.winner, 0) + points
    return [{"rank": i+1, "player_name": name, "points": score}
            for i, (name, score) in enumerate(sorted(totals.items(), key=lambda x: (-x[1], x[0])))]

@app.get("/api/ranking-rule")
def get_rule(db: Session = Depends(get_db)):
    rule = db.scalar(select(models.RankingRule).where(models.RankingRule.active == True))
    if not rule:
        rule = models.RankingRule(); db.add(rule); db.commit(); db.refresh(rule)
    return serialize(rule)

@app.put("/api/ranking-rule")
def update_rule(body: schemas.RuleIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_required(authorization, db)
    rule = db.scalar(select(models.RankingRule).where(models.RankingRule.active == True))
    if not rule:
        rule = models.RankingRule(); db.add(rule)
    rule.rule_name = body.rule_name
    rule.points_per_win = body.points_per_win
    db.commit(); db.refresh(rule)
    return serialize(rule)
