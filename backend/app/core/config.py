import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy.engine import URL, make_url

TAIPEI = ZoneInfo("Asia/Taipei")
COOKIE_NAME = "market_session"
SESSION_SECONDS = 4 * 60 * 60


def database_url() -> URL:
    if value := os.getenv("DATABASE_URL"):
        url = make_url(value)
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use PostgreSQL with psycopg 3")
        return url
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "market"),
        password=os.getenv("POSTGRES_PASSWORD", "market_dev"),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "market"),
    )


@dataclass(frozen=True)
class Settings:
    secret: str
    origins: frozenset[str]
    cookie_secure: bool

    @classmethod
    def from_environment(cls) -> "Settings":
        secret = os.getenv("APP_SECRET", "")
        if len(secret.encode()) < 32:
            raise ValueError("APP_SECRET must be at least 32 bytes")
        origins = os.getenv(
            "APP_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080",
        )
        return cls(
            secret=secret,
            origins=frozenset(value.strip().rstrip("/") for value in origins.split(",") if value.strip()),
            cookie_secure=os.getenv("APP_COOKIE_SECURE", "").lower() == "true",
        )
