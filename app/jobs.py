import logging
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import sessionmaker

from .config import Settings
from .mailer import SmtpMailer
from .news import sync_news
from .reminders import run_reminders

log = logging.getLogger("deadline_guard.jobs")


def daily_job(session_factory: sessionmaker, settings: Settings) -> None:
    """Pull the latest news, then create reminders. Each part can fail alone."""
    with session_factory() as db:
        try:
            log.info("News sync: %s", sync_news(db, settings))
        except Exception:  # keep going, reminders do not need the news
            log.exception("News sync failed")
            db.rollback()
        try:
            log.info("Reminders: %s", run_reminders(db, date.today(), SmtpMailer(settings)))
        except Exception:
            log.exception("Reminders failed")
            db.rollback()


def start_scheduler(session_factory: sessionmaker, settings: Settings) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(daily_job, "cron", hour=settings.job_hour_utc, minute=5,
                      args=[session_factory, settings], id="daily", max_instances=1, coalesce=True)
    scheduler.start()
    return scheduler
