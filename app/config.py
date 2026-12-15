from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    affiliate_1xbet_url: str = (
        "https://reffpa.com/L?tag=d_4692570m_97c_&site=4692570&ad=97"
    )
    affiliate_betwinner_url: str = "https://bwredir.com/1HZQ?p=%2Fregistration%2F&s1=telegram&s2=channel&s3=registration&s4=thd09"

    telegram_bot_token: str = ""
    telegram_channel_id: str = ""

    app_secret: str = "dev-secret"
    admin_token: str = ""  # si vide → APP_SECRET utilisé pour protéger /dashboard + /api
    app_base_url: str = "http://localhost:8000"
    database_url: str = f"sqlite:///{ROOT / 'data' / 'affiliate.db'}"

    brand_name: str = "BetandWin"
    promo_code: str = "THD09"
    default_locale: str = "fr"
    target_markets: str = "CI,SN,CM,BJ,TG"
    weekly_posts_count: int = 7
    content_tz: str = "Africa/Abidjan"

    # Analytics / pixels (vides = désactivés)
    ga4_measurement_id: str = ""
    meta_pixel_id: str = ""
    tiktok_pixel_id: str = ""

    contact_email: str = "tdorvi@gmail.com"
    telegram_public_url: str = "https://t.me/betandwin91"
    
    # Stats endpoint protection
    stats_token: str = ""

    # Pronos / calendrier frais sans redeploy (repo public raw GitHub)
    # Ex.: https://raw.githubusercontent.com/Thedy09/telegram-foot-bot/main
    bot_data_base_url: str = ""
    bot_data_cache_seconds: int = 90

    @property
    def markets(self) -> list[str]:
        return [m.strip() for m in self.target_markets.split(",") if m.strip()]

    @property
    def effective_admin_token(self) -> str:
        return (self.admin_token or self.app_secret or "").strip()

    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalise postgres:// → postgresql:// (SQLAlchemy)."""
        url = (self.database_url or "").strip()
        if not url:
            url = f"sqlite:///{ROOT / 'data' / 'affiliate.db'}"
        if url.startswith("postgres://"):
            return "postgresql://" + url[len("postgres://") :]
        return url

    def partner_url(self, partner: str) -> str:
        key = partner.lower().strip()
        if key in {"1xbet", "1x"}:
            return self.affiliate_1xbet_url
        if key in {"betwinner", "bw"}:
            return self.affiliate_betwinner_url
        raise ValueError(f"Partenaire inconnu: {partner}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
