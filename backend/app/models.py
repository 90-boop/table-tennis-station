from datetime import datetime, date
from sqlalchemy import String, Integer, Date, DateTime, Boolean, ForeignKey, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), default="player")
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    session_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EmailActionToken(Base):
    __tablename__ = "email_action_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(30), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class Player(Base):
    __tablename__ = "players"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, unique=True)
    full_name: Mapped[str] = mapped_column(String(120), index=True)
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str] = mapped_column(String(30), default="")
    playing_hand: Mapped[str] = mapped_column(String(20), default="")
    category: Mapped[str] = mapped_column(String(40), default="Open")
    club: Mapped[str] = mapped_column(String(120), default="")
    district: Mapped[str] = mapped_column(String(100), default="")
    achievements: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Tournament(Base):
    __tablename__ = "tournaments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(30), default="Singles")
    fixture_format: Mapped[str] = mapped_column(String(30), default="single_elimination", server_default="single_elimination")
    age_group: Mapped[str] = mapped_column(String(60), default="Open")
    venue: Mapped[str] = mapped_column(String(180), default="")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="Upcoming")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TournamentEntry(Base):
    __tablename__ = "tournament_entries"
    __table_args__ = (UniqueConstraint("tournament_id", "player_id", name="uq_tournament_entry_player"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id"), index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    event_type: Mapped[str] = mapped_column(String(50), default="General")
    event_date: Mapped[date] = mapped_column(Date)
    venue: Mapped[str] = mapped_column(String(180), default="")
    description: Mapped[str] = mapped_column(Text, default="")

class PlayerSelfAssessment(Base):
    __tablename__ = "player_self_assessments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), unique=True, index=True)
    strengths: Mapped[str] = mapped_column(Text, default="")
    improvements: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class TournamentFixture(Base):
    __tablename__ = "tournament_fixtures"
    __table_args__ = (UniqueConstraint("tournament_id", "round_number", "match_number", name="uq_tournament_fixture_position"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id"), index=True)
    round_number: Mapped[int] = mapped_column(Integer)
    match_number: Mapped[int] = mapped_column(Integer)
    player_a_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), nullable=True)
    player_b_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), nullable=True)
    source_a_fixture_id: Mapped[int | None] = mapped_column(ForeignKey("tournament_fixtures.id"), nullable=True)
    source_b_fixture_id: Mapped[int | None] = mapped_column(ForeignKey("tournament_fixtures.id"), nullable=True)
    winner_player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)

class Match(Base):
    __tablename__ = "matches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id"))
    category: Mapped[str] = mapped_column(String(30), default="Singles")
    player_a: Mapped[str] = mapped_column(String(180))
    player_b: Mapped[str] = mapped_column(String(180))
    score_a: Mapped[int] = mapped_column(Integer, default=0)
    score_b: Mapped[int] = mapped_column(Integer, default=0)
    winner: Mapped[str] = mapped_column(String(180), default="")
    match_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Scheduled")
    fixture_id: Mapped[int | None] = mapped_column(ForeignKey("tournament_fixtures.id"), nullable=True, unique=True)

class PlayerSkillRating(Base):
    __tablename__ = "player_skill_ratings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), unique=True, index=True)
    serve: Mapped[int] = mapped_column(Integer)
    forehand: Mapped[int] = mapped_column(Integer)
    backhand: Mapped[int] = mapped_column(Integer)
    footwork: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class RankingRule(Base):
    __tablename__ = "ranking_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_name: Mapped[str] = mapped_column(String(120), default="Demo win points")
    points_per_win: Mapped[int] = mapped_column(Integer, default=10)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
