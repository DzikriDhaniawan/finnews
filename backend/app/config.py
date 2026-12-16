import os
import tempfile
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FinNews"
    app_env: str = "development"
    database_path: str = "./data/forex_rag.db"

    # Mode mesin default: pure-rag (100% lokal tanpa LLM eksternal)
    llm_provider: str = "pure-rag"
    llm_model: str = ""
    llm_api_key: str = ""

    # Scheduler otomatis & kesegaran data
    sync_on_startup: bool = True
    auto_sync_interval_minutes: int = 15
    news_retention_days: int = 14
    daily_briefing_hour: int = 7
    daily_briefing_minute: int = 0

    frontend_origin: str = "http://localhost:5173"

    # Sumber RSS Berita Keuangan & Forex (publik, paralel, tanpa API key)
    rss_feeds: list[dict[str, str]] = [
        {"name": "FXStreet", "url": "https://www.fxstreet.com/rss/news"},
        {"name": "ForexLive", "url": "https://www.forexlive.com/feed/news"},
        {"name": "Investing Forex", "url": "https://www.investing.com/rss/news_1.rss"},
        {"name": "CNBC Economy", "url": "https://www.cnbc.com/id/20910258/device/rss/rss.html"},
        {
            "name": "Google News Forex",
            "url": "https://news.google.com/rss/search?q=(forex+OR+EUR/USD+OR+XAU/USD+OR+USD/JPY+OR+%22Federal+Reserve%22+OR+ECB+OR+BoJ)+when:2d&hl=en-US&gl=US&ceid=US:en",
        },
        {
            "name": "Google News Macro & Gold",
            "url": "https://news.google.com/rss/search?q=(%22US+Dollar%22+OR+%22Gold+price%22+OR+CPI+inflation+OR+Nonfarm+Payrolls+OR+interest+rate)+when:2d&hl=en-US&gl=US&ceid=US:en",
        },
        {
            "name": "Google News IDR & Rupiah",
            "url": "https://news.google.com/rss/search?q=(%22USD/IDR%22+OR+%22Indonesian+rupiah%22+OR+%22kurs+rupiah%22+OR+%22nilai+tukar+rupiah%22+OR+%22Bank+Indonesia%22+rupiah)+when:3d&hl=id&gl=ID&ceid=ID:id",
        },
        {"name": "MarketWatch Economy", "url": "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines"},
    ]

    # Sumber Feed JSON Kalender Ekonomi (minggu ini + minggu depan)
    economic_calendar_urls: list[str] = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.json",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_serverless(self) -> bool:
        return bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))

    @property
    def resolved_db_path(self) -> Path:
        if self.is_serverless:
            path = Path(tempfile.gettempdir()) / "forex_rag.db"
            path.parent.mkdir(parents=True, exist_ok=True)
            return path
        base_dir = Path(__file__).resolve().parent.parent
        path = Path(self.database_path)
        if not path.is_absolute():
            path = (base_dir / path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
