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
    affiliate_betwinner_url: str = "https://bwredir.com/1HZQ?p=%2Fregistration%2F"

    telegram_bot_token: str = ""
    telegram_channel_id: str = ""

    app_secret: str = "dev-secret"
    app_base_url: str = "http://localhost:8000"
    database_url: str = f"sqlite:///{ROOT / 'data' / 'affiliate.db'}"

    brand_name: str = "TipMaster Pro"
    default_locale: str = "fr"
    target_markets: str = "CI,SN,CM,BJ,TG"
    weekly_posts_count: int = 7
    content_tz: str = "Africa/Abidjan"

    @property
    def markets(self) -> list[str]:
        return [m.strip() for m in self.target_markets.split(",") if m.strip()]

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
