import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from .config import Settings

log = logging.getLogger("deadline_guard.mail")


class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> bool: ...


class SmtpMailer:
    """Sends real email when SMTP is set. With no SMTP host it only logs, so the app still works."""

    def __init__(self, settings: Settings):
        self.s = settings

    def send(self, to: str, subject: str, body: str) -> bool:
        if not self.s.smtp_host:
            log.info("Email not sent (no SMTP host). To=%s Subject=%s", to, subject)
            return False
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.s.smtp_from, to, subject
        msg.set_content(body)
        try:
            with smtplib.SMTP(self.s.smtp_host, self.s.smtp_port, timeout=20) as smtp:
                smtp.starttls()
                if self.s.smtp_user:
                    smtp.login(self.s.smtp_user, self.s.smtp_password)
                smtp.send_message(msg)
            return True
        except (smtplib.SMTPException, OSError) as exc:
            log.warning("Email failed: %s", exc)
            return False
