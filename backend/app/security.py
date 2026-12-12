import os, hashlib, hmac, secrets
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
_configured_secret = os.getenv("SECRET_KEY", "").strip()
if APP_ENV == "production" and (
    len(_configured_secret) < 32
    or any(marker in _configured_secret.lower() for marker in ("replace", "change-this", "local-only", "your-secret"))
):
    raise RuntimeError("Production requires a private SECRET_KEY with at least 32 characters.")

SECRET_KEY = _configured_secret or "LOCAL-ONLY-change-this-secret-before-deployment-2026"
ALGORITHM = "HS256"
TOKEN_HOURS = 12
PASSWORD_ITERATIONS = 310_000

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        parts = stored.split("$")
        if len(parts) == 2:
            salt_hex, digest_hex = parts
            iterations = PASSWORD_ITERATIONS
        elif len(parts) == 4 and parts[0] == "pbkdf2_sha256":
            _, iteration_text, salt_hex, digest_hex = parts
            iterations = int(iteration_text)
            if not 100_000 <= iterations <= 2_000_000:
                return False
        else:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), iterations)
        return secrets.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False


DUMMY_PASSWORD_HASH = hash_password("station-login-timing-check")

def create_token(user_id: int, role: str, session_version: int = 0) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode(
        {"sub": str(user_id), "role": role, "sv": session_version, "exp": exp},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

def admin_credential_version(email: str, password: str) -> str:
    message = f"{email.lower().strip()}\0{password}".encode("utf-8")
    return hmac.new(SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()

def create_environment_admin_token(email: str, password: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode(
        {
            "sub": "environment-admin",
            "role": "admin",
            "auth_provider": "environment",
            "credential_version": admin_credential_version(email, password),
            "exp": exp,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

def decode_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
