from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, Integer, String, Text, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


class Click(Base):
    __tablename__ = "clicks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    click_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    partner: Mapped[str] = mapped_column(String(32), index=True)
    source: Mapped[str] = mapped_column(String(64), index=True, default="direct")
    campaign: Mapped[str] = mapped_column(String(128), index=True, default="organic")
    ref_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    referrer: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ip_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class Conversion(Base):
    __tablename__ = "conversions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner: Mapped[str] = mapped_column(String(32), index=True)
    source: Mapped[str] = mapped_column(String(64), index=True, default="manual")
    campaign: Mapped[str] = mapped_column(String(128), index=True, default="organic")
    click_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    player_ref: Mapped[str] = mapped_column(String(128), default="")
    revenue: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(128), default="")
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ContentPost(Base):
    __tablename__ = "content_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    week_key: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    body_md: Mapped[str] = mapped_column(Text)
    partner: Mapped[str] = mapped_column(String(32), default="1xbet")
    channel: Mapped[str] = mapped_column(String(32), default="blog")
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    telegram_message_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class WeeklyRun(Base):
    __tablename__ = "weekly_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    week_key: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    posts_generated: Mapped[int] = mapped_column(Integer, default=0)
    posts_published: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PageView(Base):
    __tablename__ = "page_views"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    path: Mapped[str] = mapped_column(String(512), index=True)
    src: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    campaign: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    referrer: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(8), nullable=True, index=True)
    ip_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Integer 0/1 (pas Boolean) : compatible SQLite + Postgres/psycopg2
    is_bot: Mapped[int] = mapped_column(Integer, default=0, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


settings = get_settings()
_db_url = settings.sqlalchemy_database_url
_is_sqlite = _db_url.startswith("sqlite")
engine = create_engine(
    _db_url,
    pool_pre_ping=not _is_sqlite,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    Path = __import__("pathlib").Path
    if _is_sqlite:
        Path("data").mkdir(exist_ok=True)
    Base.metadata.create_all(bind=engine)
    # Colonnes ajoutées sur SQLite existant (best effort)
    if _is_sqlite:
        with engine.begin() as conn:
            cols_clicks = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(clicks)").fetchall()}
            if "click_id" not in cols_clicks:
                conn.exec_driver_sql("ALTER TABLE clicks ADD COLUMN click_id VARCHAR(64)")
            if "ref_code" not in cols_clicks:
                conn.exec_driver_sql("ALTER TABLE clicks ADD COLUMN ref_code VARCHAR(64)")
            if "referrer" not in cols_clicks:
                conn.exec_driver_sql("ALTER TABLE clicks ADD COLUMN referrer VARCHAR(512)")
            cols_conv = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(conversions)").fetchall()}
            if "click_id" not in cols_conv:
                conn.exec_driver_sql("ALTER TABLE conversions ADD COLUMN click_id VARCHAR(64)")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
