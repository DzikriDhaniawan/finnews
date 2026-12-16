import json
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.database import db_cursor, parse_json_field
from app.services.analyzer import get_market_analytics


def generate_daily_briefing(force_refresh: bool = False) -> dict[str, Any]:
    """Menghasilkan ringkasan harian otomatis dari berita keuangan & kalender ekonomi.

    Saat LLM masih dalam mode placeholder, ringkasan disusun secara otomatis
    menggunakan agregasi statistik sentimen, ekstrak berita terbaru, dan kalender
    High Impact. Nantinya mudah di-upgrade agar narasi ditulis langsung oleh LLM.
    """
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if not force_refresh:
        existing = get_daily_briefing_by_date(today_str)
        if existing:
            return existing

    analytics = get_market_analytics()
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, title, summary, source, published_at, currencies, sentiment_label, sentiment_score
            FROM news_articles
            ORDER BY published_at DESC
            LIMIT 12
            """
        )
        recent_news = [dict(r) for r in cur.fetchall()]

        now_utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        cur.execute(
            """
            SELECT id, title, country, event_date, impact, forecast, previous, actual, notes
            FROM economic_events
            WHERE LOWER(impact) IN ('high', 'medium')
              AND event_date >= ?
            ORDER BY CASE LOWER(impact) WHEN 'high' THEN 1 ELSE 2 END, event_date ASC
            LIMIT 8
            """,
            (now_utc_str,),
        )
        upcoming_events = [dict(r) for r in cur.fetchall()]

    for row in recent_news:
        row["currencies"] = parse_json_field(row["currencies"], [])

    overall_mood = analytics["overall_sentiment"]
    high_events = [e for e in upcoming_events if e["impact"].lower() == "high"]
    total_high_impact = analytics["high_impact_events_count"]
    dist = analytics["sentiment_distribution"]

    bullish_currs = [c["currency"] for c in analytics["currencies"] if c["bias"] == "Bullish"]
    bearish_currs = [c["currency"] for c in analytics["currencies"] if c["bias"] == "Bearish"]
    neutral_currs = [c["currency"] for c in analytics["currencies"] if c["bias"] == "Neutral"][:3]

    headline = (
        f"Ringkasan Pasar Harian ({today_str}): Sentimen {overall_mood} · "
        f"{total_high_impact} Agenda High-Impact Mendatang"
    )

    top_catalysts_text = ", ".join(c["keyword"] for c in analytics["top_catalysts"][:4]) or "kebijakan bank sentral dan inflasi"
    mood_phrase = (
        "cenderung konstruktif (Bullish)"
        if overall_mood == "Bullish"
        else "berada di bawah tekanan jual (Bearish)"
        if overall_mood == "Bearish"
        else "berada dalam fase konsolidasi yang cenderung hati-hati (Mixed / Neutral)"
    )

    # Susun rincian bias per mata uang yang informatif
    currency_clauses: list[str] = []
    if bullish_currs:
        currency_clauses.append(f"dukungan sentimen positif terlihat pada {', '.join(bullish_currs)}")
    if bearish_currs:
        currency_clauses.append(f"tekanan fundamental membayangi {', '.join(bearish_currs)}")
    if neutral_currs:
        currency_clauses.append(f"pergerakan {', '.join(neutral_currs)} masih relatif seimbang")
    if len(currency_clauses) == 1:
        currency_detail = currency_clauses[0]
    elif len(currency_clauses) == 2:
        currency_detail = f"{currency_clauses[0]}, sedangkan {currency_clauses[1]}"
    elif len(currency_clauses) >= 3:
        currency_detail = f"{currency_clauses[0]}, {currency_clauses[1]}, sementara {currency_clauses[2]}"
    else:
        currency_detail = "seluruh mata uang utama bergerak relatif seimbang"

    # Sebutkan 2 agenda High Impact terdekat sebagai informasi konkret
    nearest_high_labels = [
        f"{ev['country']} {ev['title']} ({ev['event_date']})"
        for ev in high_events[:2]
    ]
    calendar_sentence = (
        f"Pada kalender ekonomi mendatang, terdapat {total_high_impact} rilis berdampak tinggi (High Impact) "
        f"yang berpotensi memicu volatilitas jangka pendek, dengan fokus terdekat tertuju pada {' dan '.join(nearest_high_labels)}."
        if nearest_high_labels
        else f"Pada kalender ekonomi mendatang, tercatat {analytics['total_events']} agenda terjadwal dengan tingkat volatilitas diperkirakan tetap terkendali."
    )

    executive_summary = (
        f"Berdasarkan pemetaan terhadap {analytics['total_articles']} artikel berita keuangan live dan {analytics['total_events']} agenda ekonomi mendatang, "
        f"sentimen pasar valuta asing global hari ini {mood_phrase} dengan skor agregat {analytics['overall_score']:+.2f} "
        f"({dist.get('bullish', 0)} bullish, {dist.get('neutral', 0)} netral, dan {dist.get('bearish', 0)} bearish). "
        f"Tema utama yang menggerakkan ekspektasi pasar berpusat pada {top_catalysts_text}. "
        f"Secara sektoral antar mata uang, {currency_detail}. "
        f"{calendar_sentence}"
    )

    key_highlights: list[str] = []
    for art in recent_news[:5]:
        pair_tag = "/".join(art["currencies"][:2]) if art["currencies"] else "GLOBAL"
        key_highlights.append(
            f"[{pair_tag} · {art['sentiment_label'].capitalize()}] {art['title']} ({art['source']})"
        )

    currency_outlooks: list[dict[str, Any]] = []
    for c in analytics["currencies"][:6]:
        if c["bias"] == "Bullish":
            outlook_note = (
                f"Didukung dominasi sentimen positif ({c['bullish_count']} bullish berbanding {c['bearish_count']} bearish)."
            )
        elif c["bias"] == "Bearish":
            outlook_note = (
                f"Menghadapi tekanan sentimen negatif ({c['bearish_count']} bearish berbanding {c['bullish_count']} bullish)."
            )
        else:
            outlook_note = (
                "Pergerakan cenderung konsolidatif sembari menanti katalis data makro terbaru."
            )

        if c["high_impact_events"] > 0:
            outlook_note += f" Tercatat {c['high_impact_events']} agenda High-Impact mendatang."

        currency_outlooks.append(
            {
                "currency": c["currency"],
                "bias": c["bias"],
                "score": c["average_score"],
                "articles": c["article_count"],
                "high_impact_events": c["high_impact_events"],
                "summary": outlook_note,
                "latest_headline": c["latest_headline"],
            }
        )

    generated_by = "FinNews Engine"
    total_sources_analyzed = analytics["total_articles"] + analytics["total_events"]
    now_iso = datetime.now(timezone.utc).isoformat()

    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO daily_briefings (
                briefing_date, market_mood, headline, executive_summary,
                key_highlights, high_impact_events, currency_outlooks,
                sources_count, generated_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(briefing_date) DO UPDATE SET
                market_mood = excluded.market_mood,
                headline = excluded.headline,
                executive_summary = excluded.executive_summary,
                key_highlights = excluded.key_highlights,
                high_impact_events = excluded.high_impact_events,
                currency_outlooks = excluded.currency_outlooks,
                sources_count = excluded.sources_count,
                generated_by = excluded.generated_by,
                created_at = excluded.created_at
            """,
            (
                today_str,
                overall_mood,
                headline,
                executive_summary,
                json.dumps(key_highlights),
                json.dumps(upcoming_events[:6]),
                json.dumps(currency_outlooks),
                total_sources_analyzed,
                generated_by,
                now_iso,
            ),
        )

    return get_daily_briefing_by_date(today_str) or {
        "briefing_date": today_str,
        "market_mood": overall_mood,
        "headline": headline,
        "executive_summary": executive_summary,
        "key_highlights": key_highlights,
        "high_impact_events": upcoming_events[:6],
        "currency_outlooks": currency_outlooks,
        "sources_count": total_sources_analyzed,
        "generated_by": generated_by,
        "created_at": now_iso,
    }


def _serialize_briefing_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "briefing_date": row["briefing_date"],
        "market_mood": row["market_mood"],
        "headline": row["headline"],
        "executive_summary": row["executive_summary"],
        "key_highlights": parse_json_field(row["key_highlights"], []),
        "high_impact_events": parse_json_field(row["high_impact_events"], []),
        "currency_outlooks": parse_json_field(row["currency_outlooks"], []),
        "sources_count": row["sources_count"],
        "generated_by": row["generated_by"],
        "created_at": row["created_at"],
    }


def get_daily_briefing_by_date(briefing_date: str) -> dict[str, Any] | None:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM daily_briefings WHERE briefing_date = ?", (briefing_date,))
        row = cur.fetchone()
        return _serialize_briefing_row(dict(row)) if row else None


def get_latest_daily_briefing() -> dict[str, Any]:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM daily_briefings ORDER BY briefing_date DESC LIMIT 1")
        row = cur.fetchone()
        if row:
            return _serialize_briefing_row(dict(row))
    return generate_daily_briefing(force_refresh=True)


def list_briefing_history(limit: int = 10) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM daily_briefings ORDER BY briefing_date DESC LIMIT ?",
            (limit,),
        )
        return [_serialize_briefing_row(dict(r)) for r in cur.fetchall()]
