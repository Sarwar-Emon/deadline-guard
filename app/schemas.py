from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from .models import STAGES
from .security import MAX_PASSWORD_BYTES


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def not_too_long_for_bcrypt(cls, v: str) -> str:
        if len(v.encode()) > MAX_PASSWORD_BYTES:
            raise ValueError("Password is too long. Use at most 72 characters.")
        return v


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileIn(BaseModel):
    stage: str = "student"
    is_stem: bool = False
    program_end_date: date | None = None
    opt_recommendation_date: date | None = None
    opt_start_date: date | None = None
    opt_end_date: date | None = None
    stem_start_date: date | None = None
    stem_end_date: date | None = None
    status_end_date: date | None = None
    passport_expiry: date | None = None
    reminder_days: list[int] = Field(default_factory=lambda: [30, 7, 1], max_length=6)
    email_reminders: bool = False

    @field_validator("stage")
    @classmethod
    def known_stage(cls, v: str) -> str:
        if v not in STAGES:
            raise ValueError(f"Stage must be one of: {', '.join(STAGES)}")
        return v

    @field_validator("reminder_days")
    @classmethod
    def sane_days(cls, v: list[int]) -> list[int]:
        if any(n < 1 or n > 365 for n in v):
            raise ValueError("Reminder days must be between 1 and 365.")
        return sorted(set(v), reverse=True)

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.opt_start_date and self.opt_end_date and self.opt_end_date < self.opt_start_date:
            raise ValueError("OPT end date is before the OPT start date.")
        if self.stem_start_date and self.stem_end_date and self.stem_end_date < self.stem_start_date:
            raise ValueError("STEM OPT end date is before the STEM OPT start date.")
        return self


class EmploymentIn(BaseModel):
    employer: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date | None = None
    hours_per_week: int = Field(default=40, ge=1, le=80)

    @model_validator(mode="after")
    def end_after_start(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date is before the start date.")
        return self


class EmploymentOut(EmploymentIn):
    id: int


class DeadlineIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    due_date: date
    notes: str = Field(default="", max_length=500)
    done: bool = False


class DeadlineOut(DeadlineIn):
    id: int
