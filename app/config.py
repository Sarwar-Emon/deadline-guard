from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-change-me-dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"  # set to "production" on a server
    database_url: str = "sqlite:///./deadline_guard.db"
    secret_key: str = DEV_SECRET
    token_minutes: int = 60 * 24 * 7

    # background job: pull news, then send reminders, once a day
    scheduler_enabled: bool = True
    job_hour_utc: int = 13

    # official news source (free, no key)
    fr_base_url: str = "https://www.federalregister.gov/api/v1"
    news_lookback_days: int = 150

    # email is optional. With no SMTP host, reminders only appear inside the app.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Deadline Guard <no-reply@localhost>"

    static_dir: str = ""  # folder with the built frontend
    auth_attempts_per_minute: int = 10

    def database_url_fixed(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
