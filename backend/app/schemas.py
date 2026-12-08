from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120, pattern=r"^[\w\s.'-]+$")
    email: EmailStr
    mobile: str = Field(min_length=10, max_length=10, pattern=r"^[6-9]\d{9}$")
    password: str = Field(min_length=12, max_length=128)
    preferred_language: str = Field(default="English", pattern=r"^(English|Hindi|Marathi)$")
    consent: bool

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.lower().strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    otp: str | None = Field(default=None, min_length=6, max_length=8)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.lower().strip()


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    mobile: str | None = None
    role: str
    preferred_language: str
    consent_given: bool
    mfa_enabled: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class RecordIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=5000)


class RecordOut(BaseModel):
    id: int
    title: str
    notes: str
    owner_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CheckInCreate(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    mood: str | None = Field(default=None, max_length=40)
    language: str = Field(default="English", pattern=r"^(English|Hindi|Marathi)$")


class AnalysisOut(BaseModel):
    id: int
    method: str
    sentiment: str
    distress_score: float | None
    review_level: str
    needs_human_review: bool
    explanation: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CheckInOut(BaseModel):
    id: int
    message: str
    mood: str | None
    language: str
    created_at: datetime
    analysis: AnalysisOut | None = None


class AlertStatusIn(BaseModel):
    status: str = Field(pattern=r"^(acknowledged|in_review|resolved)$")


class InterventionCreate(BaseModel):
    alert_id: int
    action_type: str = Field(min_length=2, max_length=80)
    notes: str = Field(default="", max_length=3000)


class InterventionOut(BaseModel):
    id: int
    alert_id: int
    counsellor_id: int
    action_type: str
    notes: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
