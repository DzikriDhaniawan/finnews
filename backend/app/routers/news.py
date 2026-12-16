from fastapi import APIRouter, Query

from app.database import db_cursor, parse_json_field
from app.models import NewsItem, SyncResponse
from app.services.daily_briefing import generate_daily_briefing
from app.services.ingestion import sync_live_data

router = APIRouter(prefix="/api/news", tags=["Berita Keuangan"])


@router.get("", response_model=list[NewsItem])
def list_news(
    currency: str | None = Query(default=None, description="Filter mata uang, misal USD, EUR, XAU"),
    sentiment: str | None = Query(default=None, description="Filter sentimen: bullish, bearish, neutral"),
    q: str | None = Query(default=None, description="Cari judul atau ringkasan"),
    limit: int = Query(default=30, ge=1, le=100),
):
    with db_cursor() as cur:
        sql = """
            SELECT id, title, summary, content, source, url, published_at,
                   currencies, sentiment_label, sentiment_score, keywords
            FROM news_articles
            WHERE 1=1
        """
        params: list[object] = []

        if sentiment and sentiment.lower() in {"bullish", "bearish", "neutral"}:
            sql += " AND sentiment_label = ?"
            params.append(sentiment.lower())

        if q and q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (title LIKE ? OR summary LIKE ? OR source LIKE ?)"
            params.extend([like, like, like])

        sql += " ORDER BY published_at DESC LIMIT ?"
        params.append(limit * 2 if currency else limit)

        cur.execute(sql, tuple(params))
        rows = [dict(r) for r in cur.fetchall()]

    result = []
    target_curr = currency.upper().strip() if currency and currency.upper() != "ALL" else None
    for row in rows:
        row["currencies"] = parse_json_field(row["currencies"], [])
        row["keywords"] = parse_json_field(row["keywords"], [])
        if target_curr and target_curr not in row["currencies"]:
            continue
        result.append(row)
        if len(result) >= limit:
            break

    return result


@router.post("/sync", response_model=SyncResponse)
async def trigger_data_sync():
    res = await sync_live_data()
    # Perbarui ringkasan harian otomatis setelah sinkronisasi data baru
    generate_daily_briefing(force_refresh=True)
    return res
