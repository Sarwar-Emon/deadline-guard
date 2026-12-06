"""Creates in-app notifications (and optional emails) for deadlines and news."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .mailer import Mailer
from .models import NewsItem, Notification, Profile, User
from .news import affects_stage, news_view
from .rules.deadlines import RULES_AS_OF, build_deadlines
from .rules.profile import profile_dates

NEWS_WINDOW_DAYS = 14        # tell people about documents published in the last 2 weeks
COMMENT_WARN_DAYS = 7


def parse_days(text: str) -> list[int]:
    out = []
    for part in (text or "").split(","):
        part = part.strip()
        if part.isdigit() and 0 < int(part) <= 365:
            out.append(int(part))
    return sorted(set(out), reverse=True)


def _add(db: Session, user: User, key: str, kind: str, title: str, body: str, link: str,
         mailer: Mailer | None, send_email: bool) -> bool:
    exists = db.scalar(select(Notification.id).where(
        Notification.user_id == user.id, Notification.key == key))
    if exists:
        return False
    db.add(Notification(user_id=user.id, key=key, kind=kind, title=title, body=body, link=link))
    if send_email and mailer is not None:
        mailer.send(user.email, f"Deadline Guard: {title}", f"{title}\n\n{body}\n\n{link}".strip())
    return True


def run_reminders(db: Session, today: date, mailer: Mailer | None = None) -> dict:
    created = 0
    users = db.scalars(select(User)).all()
    recent_news = db.scalars(select(NewsItem).where(
        NewsItem.publication_date >= today - timedelta(days=NEWS_WINDOW_DAYS))).all()
    open_comment = db.scalars(select(NewsItem).where(
        NewsItem.comments_close_on.is_not(None),
        NewsItem.comments_close_on >= today,
        NewsItem.comments_close_on <= today + timedelta(days=COMMENT_WARN_DAYS))).all()

    for user in users:
        profile: Profile | None = user.profile
        if profile is None:
            continue
        email_on = profile.email_reminders
        wanted_days = parse_days(profile.reminder_days)

        # deadlines
        for d in build_deadlines(profile_dates(profile), today):
            left = (d.due - today).days
            if left in wanted_days:
                key = f"deadline:{d.key}:{d.due.isoformat()}:{left}"
                body = f"{d.title} is on {d.due.strftime('%b %d, %Y')} ({left} days from now). {d.detail}"
                if _add(db, user, key, "deadline", f"{left} days to go: {d.title}", body, d.link, mailer, email_on):
                    created += 1
        # your own deadlines
        for c in user.deadlines:
            left = (c.due_date - today).days
            if not c.done and left in wanted_days:
                key = f"custom:{c.id}:{c.due_date.isoformat()}:{left}"
                if _add(db, user, key, "deadline", f"{left} days to go: {c.title}",
                        c.notes or c.title, "", mailer, email_on):
                    created += 1

        # news that touches this person's stage
        for item in recent_news:
            view = news_view(item, today, profile.stage)
            if view["affects_you"] and view["status"] in ("proposed", "final", "order"):
                label = {"proposed": "Proposed rule", "final": "Final rule", "order": "Presidential order"}[view["status"]]
                if _add(db, user, f"news:{item.document_number}", "news",
                        f"{label}: {item.title}", item.abstract[:400], item.html_url, mailer, email_on):
                    created += 1
        for item in open_comment:
            topics = [t for t in item.topics.split(",") if t]
            if affects_stage(topics, profile.stage):
                left = (item.comments_close_on - today).days
                if _add(db, user, f"comment:{item.document_number}:{item.comments_close_on.isoformat()}",
                        "comment", f"Public comments close in {left} days: {item.title}",
                        "You can send a comment to the government before this date.",
                        item.html_url, mailer, email_on):
                    created += 1
    db.commit()
    return {"users": len(users), "notifications": created, "rules_as_of": RULES_AS_OF.isoformat()}
