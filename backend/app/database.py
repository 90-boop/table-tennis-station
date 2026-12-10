import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase

def _normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url[len("postgres://"):]
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url[len("postgresql://"):]
    return database_url


DATABASE_URL = _normalize_database_url(
    os.getenv("SUPABASE_DATABASE_URL", "").strip()
    or os.getenv("DATABASE_URL", "sqlite:///./tabletennis.db").strip()
)
is_sqlite = DATABASE_URL.lower().startswith("sqlite")
if os.getenv("APP_ENV", "development").strip().lower() == "production" and is_sqlite:
    raise RuntimeError("Production requires a configured PostgreSQL DATABASE_URL.")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True, pool_pre_ping=True)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def configure_sqlite_connection(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        if ":memory:" not in DATABASE_URL and "mode=memory" not in DATABASE_URL:
            cursor.execute("PRAGMA journal_mode=WAL").fetchone()
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
