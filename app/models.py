from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

STAGES = ["student", "post_opt", "stem_opt", "h1b", "green_card"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped["Profile"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan")
    employment: Mapped[list["EmploymentPeriod"]] = relationship(
        cascade="all, delete-orphan", order_by="EmploymentPeriod.start_date")
    deadlines: Mapped[list["CustomDeadline"]] = relationship(
        cascade="all, delete-orphan", order_by="CustomDeadline.due_date")
    notifications: Mapped[list["Notification"]] = relationship(
        cascade="all, delete-orphan", order_by="Notification.id.desc()")


class Profile(Base):
    """Dates only. We never store passport numbers, A-numbers or SEVIS IDs."""
    __tablename__ = "profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    stage: Mapped[str] = mapped_column(String(20), default="student")
    is_stem: Mapped[bool] = mapped_column(Boolean, default=False)

    program_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    opt_recommendation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    opt_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    opt_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    stem_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    stem_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    passport_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)

    reminder_days: Mapped[str] = mapped_column(String(40), default="30,7,1")
    email_reminders: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="profile")


class EmploymentPeriod(Base):
    __tablename__ = "employment_periods"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    employer: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # empty = still working
    hours_per_week: Mapped[int] = mapped_column(Integer, default=40)


class CustomDeadline(Base):
    __tablename__ = "custom_deadlines"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    due_date: Mapped[date] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(String(500), default="")
    done: Mapped[bool] = mapped_column(Boolean, default=False)


class NewsItem(Base):
    __tablename__ = "news_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(Text)
    abstract: Mapped[str] = mapped_column(Text, default="")
    doc_type: Mapped[str] = mapped_column(String(40))
    agencies: Mapped[str] = mapped_column(Text, default="")  # joined with "; "
    publication_date: Mapped[date] = mapped_column(Date, index=True)
    html_url: Mapped[str] = mapped_column(String(500))
    pdf_url: Mapped[str] = mapped_column(String(500), default="")
    comments_close_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    topics: Mapped[str] = mapped_column(String(200), default="")  # comma separated
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_notification_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(200))  # stops the same reminder being sent twice
    kind: Mapped[str] = mapped_column(String(20))  # deadline | news | comment
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Meta(Base):
    __tablename__ = "meta"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200), default="")
