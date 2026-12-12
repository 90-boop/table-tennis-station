from datetime import date
from pydantic import BaseModel, EmailStr, Field

class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    accept_terms: bool
    phone: str = Field(default="", max_length=40)
    date_of_birth: date | None = None
    gender: str = Field(default="", max_length=30)
    playing_hand: str = Field(default="", max_length=20)
    category: str = Field(default="Open", max_length=40)
    club: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=100)

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)

class EmailIn(BaseModel):
    email: EmailStr

class EmailActionIn(BaseModel):
    token: str = Field(min_length=32, max_length=128)

class PasswordResetIn(EmailActionIn):
    new_password: str = Field(min_length=12, max_length=128)

class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

class PlayerProfileUpdateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(default="", max_length=40)
    date_of_birth: date | None = None
    gender: str = Field(default="", max_length=30)
    playing_hand: str = Field(default="", max_length=20)
    category: str = Field(default="Open", max_length=40)
    club: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=100)

class PlayerIn(BaseModel):
    full_name: str
    email: str = ""
    phone: str = ""
    date_of_birth: date | None = None
    gender: str = ""
    playing_hand: str = ""
    category: str = "Open"
    club: str = ""
    district: str = ""
    achievements: str = ""

class TournamentIn(BaseModel):
    name: str
    category: str = "Singles"
    fixture_format: str = Field(default="single_elimination", pattern="^(single_elimination|round_robin)$")
    age_group: str = "Open"
    venue: str = ""
    start_date: date
    end_date: date
    status: str = "Upcoming"
    description: str = ""

class EventIn(BaseModel):
    title: str
    event_type: str = "General"
    event_date: date
    venue: str = ""
    description: str = ""

class MatchIn(BaseModel):
    tournament_id: int
    category: str = "Singles"
    player_a: str
    player_b: str
    score_a: int = Field(default=0, ge=0, le=99)
    score_b: int = Field(default=0, ge=0, le=99)
    match_date: date | None = None
    status: str = Field(default="Scheduled", pattern="^(Scheduled|Live|Completed)$")

class MatchUpdateIn(BaseModel):
    score_a: int | None = Field(default=None, ge=0, le=99)
    score_b: int | None = Field(default=None, ge=0, le=99)
    status: str | None = Field(default=None, pattern="^(Scheduled|Live|Completed)$")

class SkillRatingsIn(BaseModel):
    serve: int = Field(ge=1, le=10)
    forehand: int = Field(ge=1, le=10)
    backhand: int = Field(ge=1, le=10)
    footwork: int = Field(ge=1, le=10)

class SelfAssessmentIn(BaseModel):
    strengths: str = Field(default="", max_length=2000)
    improvements: str = Field(default="", max_length=2000)

class RuleIn(BaseModel):
    rule_name: str
    points_per_win: int = Field(ge=0, le=1000)
