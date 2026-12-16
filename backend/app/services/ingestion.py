import asyncio
import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import httpx

from app.config import settings
from app.database import db_cursor
from app.services.analyzer import analyze_article_text

# Menyimpan status sinkronisasi terakhir di memori untuk ditampilkan di /api/health & UI
LAST_SYNC_STATE: dict[str, Any] = {
    "last_synced_at": None,
    "mode": "initializing",
    "active_sources": [],
    "news_added": 0,
    "events_added": 0,
    "events_updated": 0,
    "duplicates_skipped": 0,
}

# Kata kunci relevansi agar berita dari feed umum tetap 100% fokus pada forex, makro & pasar keuangan
FINANCE_RELEVANCE_TERMS = {
    "forex", "fx", "usd", "eur", "gbp", "jpy", "xau", "aud", "cad", "chf", "nzd", "idr", "dxy",
    "dollar", "dolar", "euro", "pound", "sterling", "yen", "gold", "emas", "bullion", "franc",
    "aussie", "loonie", "rupiah", "kurs", "valas", "bank indonesia", "bi rate",
    "fed", "fomc", "powell", "ecb", "lagarde", "boe", "bailey", "boj", "ueda", "rba", "boc", "snb",
    "central bank", "bank sentral", "interest rate", "suku bunga", "rate cut", "rate hike",
    "hawkish", "dovish", "monetary policy", "kebijakan moneter",
    "inflation", "inflasi", "cpi", "pce", "ppi", "nfp", "payroll", "unemployment", "jobs", "labor", "gdp", "pmi",
    "treasury", "bond", "obligasi", "yield", "recession", "resesi", "tariff", "tarif", "trade",
    "oil", "crude", "wti", "currency", "mata uang",
    "safe-haven", "safe haven", "intervention", "intervensi", "economy", "economic", "ekonomi",
    "markets", "pasar", "retail sales",
}

TITLE_STOPWORDS = {
    "the", "a", "an", "in", "on", "at", "to", "for", "of", "as", "by", "with",
    "from", "after", "amid", "ahead", "over", "into", "is", "are", "was", "be",
}


def get_last_sync_state() -> dict[str, Any]:
    return dict(LAST_SYNC_STATE)


def _strip_html(raw: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", raw or "")
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_google_news_title(title: str) -> tuple[str, str | None]:
    """Google News RSS biasanya menyertakan ' - Nama Publisher' di akhir judul."""
    if " - " in title:
        parts = title.rsplit(" - ", 1)
        if len(parts[0]) >= 20 and len(parts[1]) <= 40:
            return parts[0].strip(), parts[1].strip()
    return title.strip(), None


def _title_tokens(title: str) -> set[str]:
    clean = re.sub(r"[^a-z0-9\s]", " ", title.lower())
    return {tok for tok in clean.split() if len(tok) >= 3 and tok not in TITLE_STOPWORDS}


def _is_near_duplicate(tokens: set[str], existing_token_sets: list[set[str]], threshold: float = 0.72) -> bool:
    if len(tokens) < 3:
        return False
    for existing in existing_token_sets:
        if not existing:
            continue
        inter = len(tokens & existing)
        union = len(tokens | existing)
        if union > 0 and (inter / union) >= threshold:
            return True
    return False


def _is_financially_relevant(title: str, summary: str) -> bool:
    combined = f"{title} {summary}".lower()
    if re.search(r"\b(eur|usd|gbp|jpy|xau|aud|cad|chf)[/\s-]?(eur|usd|gbp|jpy|xau|aud|cad|chf)\b", combined):
        return True
    return any(term in combined for term in FINANCE_RELEVANCE_TERMS)


def _parse_event_date_to_utc(raw_date: str) -> str:
    """Konversi timestamp kalender (misal ISO-8601 dengan offset -05:00) ke UTC presisi."""
    if not raw_date:
        return ""
    cleaned = raw_date.strip()
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return cleaned.replace("T", " ")[:16]


def _is_low_signal_roundup(title: str, summary: str) -> bool:
    """Menyaring artikel rangkuman campuran yang hanya menumpuk banyak judul acak."""
    t_low = title.lower()
    s_low = summary.lower()
    if any(k in t_low for k in ("news wrap", "headlines wrap", "roundup", "digest:")):
        return True
    if s_low.startswith("articles:") and len(summary) > 180:
        return True
    return False


def _make_external_id(prefix: str, unique_str: str) -> str:
    digest = hashlib.sha256(unique_str.encode("utf-8")).hexdigest()[:20]
    return f"{prefix}_{digest}"


def _parse_pub_date(raw_date: str | None) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).isoformat()
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def _upsert_news_items(items: list[dict[str, Any]], deduplicate: bool = True) -> tuple[int, int]:
    """Menyimpan berita baru dengan deduplikasi kemiripan judul agar tidak duplikat lintas portal."""
    added = 0
    duplicates_skipped = 0

    with db_cursor() as cur:
        existing_token_sets: list[set[str]] = []
        if deduplicate:
            cur.execute(
                """
                SELECT title FROM news_articles
                WHERE external_id NOT LIKE 'seed_news_%'
                ORDER BY published_at DESC
                LIMIT 250
                """
            )
            existing_token_sets = [_title_tokens(r["title"]) for r in cur.fetchall()]

        # Urutkan dari berita paling baru agar versi paling update yang tersimpan dulu
        sorted_items = sorted(items, key=lambda x: x.get("published_at", ""), reverse=True)

        for item in sorted_items:
            tokens = _title_tokens(item["title"])
            if deduplicate and _is_near_duplicate(tokens, existing_token_sets):
                duplicates_skipped += 1
                continue

            analysis = analyze_article_text(
                item["title"], item["summary"], item.get("content", "")
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO news_articles (
                    external_id, title, summary, content, source, url,
                    published_at, currencies, sentiment_label, sentiment_score, keywords
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["external_id"],
                    item["title"],
                    item["summary"],
                    item.get("content") or item["summary"],
                    item["source"],
                    item["url"],
                    item["published_at"],
                    json.dumps(analysis["currencies"]),
                    analysis["sentiment_label"],
                    analysis["sentiment_score"],
                    json.dumps(analysis["keywords"]),
                ),
            )
            if cur.rowcount > 0:
                added += 1
                if deduplicate:
                    existing_token_sets.append(tokens)
            else:
                duplicates_skipped += 1

    return added, duplicates_skipped


def _upsert_calendar_events(events: list[dict[str, Any]]) -> tuple[int, int]:
    """Upsert kalender ekonomi: menyisipkan event baru DAN memperbarui angka Actual/Forecast saat rilis."""
    added = 0
    updated = 0
    with db_cursor() as cur:
        for ev in events:
            cur.execute(
                "SELECT id, actual, forecast, previous, impact FROM economic_events WHERE external_id = ?",
                (ev["external_id"],),
            )
            existing = cur.fetchone()
            if not existing:
                cur.execute(
                    """
                    INSERT INTO economic_events (
                        external_id, title, country, event_date, impact,
                        forecast, previous, actual, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ev["external_id"],
                        ev["title"],
                        ev["country"].upper(),
                        ev["event_date"],
                        ev["impact"],
                        ev.get("forecast", ""),
                        ev.get("previous", ""),
                        ev.get("actual", ""),
                        ev.get("notes", ""),
                    ),
                )
                added += 1
            else:
                new_actual = ev.get("actual", "")
                new_forecast = ev.get("forecast", "")
                new_previous = ev.get("previous", "")
                new_impact = ev["impact"]
                new_notes = ev.get("notes", "")
                cur.execute("SELECT event_date, notes FROM economic_events WHERE id = ?", (existing["id"],))
                prev_extra = cur.fetchone()
                if (
                    existing["actual"] != new_actual
                    or existing["forecast"] != new_forecast
                    or existing["previous"] != new_previous
                    or existing["impact"] != new_impact
                    or prev_extra["event_date"] != ev["event_date"]
                    or prev_extra["notes"] != new_notes
                ):
                    cur.execute(
                        """
                        UPDATE economic_events
                        SET event_date = ?, impact = ?, forecast = ?, previous = ?, actual = ?, notes = ?
                        WHERE id = ?
                        """,
                        (
                            ev["event_date"],
                            new_impact,
                            new_forecast,
                            new_previous,
                            new_actual,
                            new_notes,
                            existing["id"],
                        ),
                    )
                    updated += 1

    return added, updated


def _clear_sample_data_if_live_ready(has_live_news: bool, has_live_events: bool) -> None:
    """Menghapus data sample awal secara otomatis begitu data live berhasil masuk."""
    with db_cursor() as cur:
        if has_live_news:
            cur.execute("DELETE FROM news_articles WHERE external_id LIKE 'seed_news_%'")
        if has_live_events:
            cur.execute("DELETE FROM economic_events WHERE external_id LIKE 'seed_ev_%'")


def _prune_stale_news() -> int:
    """Membersihkan berita yang lebih lama dari `news_retention_days` agar DB tetap ringan & segar."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.news_retention_days)).isoformat()
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM news_articles")
        total = cur.fetchone()["cnt"]
        if total <= 30:
            return 0
        cur.execute(
            """
            DELETE FROM news_articles
            WHERE published_at < ?
              AND id NOT IN (
                  SELECT id FROM news_articles ORDER BY published_at DESC LIMIT 30
              )
            """,
            (cutoff,),
        )
        return cur.rowcount


def seed_sample_data_if_empty() -> dict[str, int]:
    """Menyediakan dataset awal yang realistis jika database masih kosong (fallback offline)."""
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM news_articles")
        news_cnt = cur.fetchone()["cnt"]
        cur.execute("SELECT COUNT(*) AS cnt FROM economic_events")
        ev_cnt = cur.fetchone()["cnt"]

    now = datetime.now(timezone.utc)
    news_added = 0
    events_added = 0

    if news_cnt == 0:
        sample_news = [
            {
                "external_id": "seed_news_01",
                "title": "US Dollar rallies as hawkish Fed officials signal patience on interest rate cuts",
                "summary": "The US Dollar Index (DXY) gained momentum after Federal Reserve policymakers emphasized resilient labor data and sticky core inflation, tempering near-term rate cut bets.",
                "content": "The US Dollar rallied broadly against major peers as multiple Federal Reserve officials reiterated a hawkish stance on monetary policy. Higher Treasury yields provided firm support for USD while markets await upcoming US CPI and Nonfarm Payrolls (NFP) releases.",
                "source": "FXStreet (Sample)",
                "url": "https://www.fxstreet.com/news",
                "published_at": (now - timedelta(hours=1)).isoformat(),
            },
            {
                "external_id": "seed_news_02",
                "title": "EUR/USD faces downside pressure amid Eurozone manufacturing slowdown and dovish ECB tone",
                "summary": "EUR/USD retreated below key technical support as weak German PMI numbers reinforced expectations that the ECB could maintain an accommodative stance.",
                "content": "The Euro weakened against the US Dollar following softer Eurozone PMI data. Traders cited diverging central bank outlooks between a dovish ECB and a cautious Fed as the primary bearish catalyst for EUR/USD.",
                "source": "ForexLive (Sample)",
                "url": "https://www.forexlive.com/",
                "published_at": (now - timedelta(hours=2, minutes=30)).isoformat(),
            },
            {
                "external_id": "seed_news_03",
                "title": "Gold (XAU/USD) climbs on safe-haven demand despite firm US Treasury yields",
                "summary": "Spot gold pushed higher as geopolitical risk and central bank buying attracted safe-haven flows into bullion ahead of major US inflation data.",
                "content": "XAU/USD staged a resilient rebound during the European session. Analysts note that safe-haven demand and steady physical accumulation continue to offset headwinds from a stronger US Dollar, keeping gold sentiment moderately bullish.",
                "source": "Investing Forex (Sample)",
                "url": "https://www.investing.com/currencies/xau-usd",
                "published_at": (now - timedelta(hours=3, minutes=15)).isoformat(),
            },
            {
                "external_id": "seed_news_04",
                "title": "USD/JPY edges higher as traders monitor Bank of Japan yield guidance and intervention risk",
                "summary": "The Japanese Yen stayed under pressure near multi-week lows while market participants weighed BoJ Governor Ueda's comments on gradual policy normalization.",
                "content": "USD/JPY climbed steadily as US-Japan yield spreads remained wide. Although Bank of Japan officials signaled vigilance over excessive Yen volatility and potential FX intervention, carry trade flows kept the JPY on the defensive.",
                "source": "FXStreet (Sample)",
                "url": "https://www.fxstreet.com/currencies/usdjpy",
                "published_at": (now - timedelta(hours=5)).isoformat(),
            },
            {
                "external_id": "seed_news_05",
                "title": "GBP/USD rebounds after UK services inflation beats consensus forecast",
                "summary": "Pound Sterling surged as stubborn UK services CPI reduced odds of an immediate Bank of England rate cut, boosting UK gilt yields.",
                "content": "GBP/USD gained traction following stronger-than-expected UK inflation metrics. Economists noted that persistent wage growth and services inflation could keep the Bank of England hawkish for longer than previously anticipated.",
                "source": "CNBC Economy (Sample)",
                "url": "https://www.cnbc.com/economy/",
                "published_at": (now - timedelta(hours=6, minutes=45)).isoformat(),
            },
            {
                "external_id": "seed_news_06",
                "title": "AUD/USD slips as softer commodity prices and China growth concerns weigh on Aussie",
                "summary": "The Australian Dollar declined amid cautious risk sentiment and muted industrial demand expectations, despite a relatively steady RBA outlook.",
                "content": "AUD/USD retreated in Asian trading as iron ore prices eased and investors turned cautious ahead of key regional trade figures. RBA commentary remained balanced, leaving the Aussie sensitive to external macro catalysts.",
                "source": "ForexLive (Sample)",
                "url": "https://www.forexlive.com/",
                "published_at": (now - timedelta(hours=9)).isoformat(),
            },
            {
                "external_id": "seed_news_07",
                "title": "USD/CAD steadies as stronger crude oil prices offer support to the Canadian Dollar",
                "summary": "The Loonie found modest support from rebounding WTI crude oil benchmarks, keeping USD/CAD confined within a tight range ahead of Canadian employment figures.",
                "content": "CAD held steady against USD as energy markets rallied on tightening inventory reports. Market participants now turn their focus to upcoming Bank of Canada commentary and Canada GDP updates.",
                "source": "Investing Forex (Sample)",
                "url": "https://www.investing.com/currencies/usd-cad",
                "published_at": (now - timedelta(hours=12)).isoformat(),
            },
            {
                "external_id": "seed_news_08",
                "title": "Swiss Franc attracts defensive bids as European equity volatility picks up",
                "summary": "CHF strengthened mildly against EUR as investors hedged short-term European growth risks ahead of key ECB speeches.",
                "content": "EUR/CHF drifted lower on safe-haven demand for the Swiss Franc. Traders remain attentive to Swiss National Bank inflation projections and potential commentary on franc strength.",
                "source": "FXStreet (Sample)",
                "url": "https://www.fxstreet.com/news",
                "published_at": (now - timedelta(hours=15)).isoformat(),
            },
        ]
        news_added, _ = _upsert_news_items(sample_news, deduplicate=False)

    if ev_cnt == 0:
        today = now.replace(minute=0, second=0, microsecond=0)
        sample_events = [
            {
                "external_id": "seed_ev_01",
                "title": "US Core CPI (MoM)",
                "country": "USD",
                "event_date": (today + timedelta(hours=5)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "High",
                "forecast": "0.3%",
                "previous": "0.3%",
                "actual": "",
                "notes": "Indikator utama inflasi AS yang sangat memengaruhi arah suku bunga The Fed dan USD.",
            },
            {
                "external_id": "seed_ev_02",
                "title": "ECB President Lagarde Speaks",
                "country": "EUR",
                "event_date": (today + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "High",
                "forecast": "-",
                "previous": "-",
                "actual": "",
                "notes": "Pidato Presiden ECB berpotensi memicu volatilitas tinggi pada EUR/USD dan EUR/GBP.",
            },
            {
                "external_id": "seed_ev_03",
                "title": "UK GDP (MoM)",
                "country": "GBP",
                "event_date": (today + timedelta(days=1, hours=2)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "Medium",
                "forecast": "0.2%",
                "previous": "0.1%",
                "actual": "",
                "notes": "Mengukur momentum pertumbuhan ekonomi Inggris.",
            },
            {
                "external_id": "seed_ev_04",
                "title": "US Nonfarm Payrolls (NFP)",
                "country": "USD",
                "event_date": (today + timedelta(days=2, hours=6)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "High",
                "forecast": "185K",
                "previous": "210K",
                "actual": "",
                "notes": "Rilis data tenaga kerja AS paling berpengaruh bagi pasar forex dan emas (XAU/USD).",
            },
            {
                "external_id": "seed_ev_05",
                "title": "US Unemployment Rate",
                "country": "USD",
                "event_date": (today + timedelta(days=2, hours=6)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "High",
                "forecast": "4.1%",
                "previous": "4.1%",
                "actual": "",
                "notes": "Dirilis bersamaan dengan NFP untuk mengukur ketatnya pasar tenaga kerja AS.",
            },
            {
                "external_id": "seed_ev_06",
                "title": "BoJ Policy Rate & Outlook Report",
                "country": "JPY",
                "event_date": (today + timedelta(days=3, hours=1)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "High",
                "forecast": "0.50%",
                "previous": "0.50%",
                "actual": "",
                "notes": "Keputusan suku bunga Bank of Japan dan sinyal normalisasi kebijakan moneter.",
            },
            {
                "external_id": "seed_ev_07",
                "title": "Australia Employment Change",
                "country": "AUD",
                "event_date": (today + timedelta(days=3, hours=4)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "Medium",
                "forecast": "22.5K",
                "previous": "15.9K",
                "actual": "",
                "notes": "Data tenaga kerja Australia sebagai acuan arah suku bunga RBA.",
            },
            {
                "external_id": "seed_ev_08",
                "title": "Canada Core Retail Sales (MoM)",
                "country": "CAD",
                "event_date": (today + timedelta(days=4, hours=5)).strftime("%Y-%m-%d %H:%M UTC"),
                "impact": "Medium",
                "forecast": "0.4%",
                "previous": "0.2%",
                "actual": "",
                "notes": "Indikator belanja konsumen Kanada yang memengaruhi USD/CAD.",
            },
        ]
        events_added, _ = _upsert_calendar_events(sample_events)

    return {"news_added": news_added, "events_added": events_added}


async def _fetch_single_rss(client: httpx.AsyncClient, feed_cfg: dict[str, str]) -> tuple[str | None, list[dict[str, Any]]]:
    items: list[dict[str, Any]] = []
    try:
        resp = await client.get(feed_cfg["url"])
        if resp.status_code != 200:
            return None, []
        parsed = feedparser.parse(resp.text)
        if not parsed.entries:
            return None, []

        is_google = "Google News" in feed_cfg["name"]
        for entry in parsed.entries[:18]:
            raw_title = _strip_html(getattr(entry, "title", ""))
            if not raw_title:
                continue

            source_name = feed_cfg["name"]
            if is_google:
                title, publisher = _clean_google_news_title(raw_title)
                if publisher:
                    source_name = publisher
            else:
                title = raw_title

            raw_summary = getattr(entry, "summary", "") or getattr(entry, "description", "")
            summary = _strip_html(raw_summary)[:500]
            # Google News summary sering hanya mengulang judul + nama publisher
            if not summary or len(summary) < 30 or summary.lower().startswith(title.lower()[:30]):
                summary = title

            if _is_low_signal_roundup(title, summary):
                continue

            if not _is_financially_relevant(title, summary):
                continue

            url = getattr(entry, "link", "") or feed_cfg["url"]
            pub_raw = getattr(entry, "published", None) or getattr(entry, "updated", None)
            pub_iso = _parse_pub_date(pub_raw)
            ext_id = _make_external_id("rss", f"{source_name}|{title.lower()}")

            items.append(
                {
                    "external_id": ext_id,
                    "title": title,
                    "summary": summary,
                    "content": summary,
                    "source": source_name,
                    "url": url,
                    "published_at": pub_iso,
                }
            )
        return (feed_cfg["name"] if items else None), items
    except Exception:
        return None, []


async def _fetch_single_calendar(client: httpx.AsyncClient, url: str) -> tuple[str | None, list[dict[str, Any]]]:
    events: list[dict[str, Any]] = []
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return None, []
        raw_events = resp.json()
        if not isinstance(raw_events, list) or not raw_events:
            return None, []

        for ev in raw_events:
            title = str(ev.get("title") or "").strip()
            country = str(ev.get("country") or "USD").strip().upper()
            ev_date_raw = str(ev.get("date") or "").strip()
            impact = str(ev.get("impact") or "Low").strip()
            if not title:
                continue
            ev_date_utc = _parse_event_date_to_utc(ev_date_raw)
            # ID stabil berbasis negara + judul + tanggal UTC (YYYY-MM-DD) agar update akurat
            ext_id = _make_external_id("cal", f"{country}|{title.lower()}|{ev_date_utc[:10]}")
            events.append(
                {
                    "external_id": ext_id,
                    "title": title,
                    "country": country,
                    "event_date": ev_date_utc,
                    "impact": impact if impact in {"High", "Medium", "Low", "Holiday"} else "Low",
                    "forecast": str(ev.get("forecast") or "").strip(),
                    "previous": str(ev.get("previous") or "").strip(),
                    "actual": str(ev.get("actual") or "").strip(),
                    "notes": "",
                }
            )
        label = "ForexFactory Calendar (Next Week)" if "nextweek" in url else "ForexFactory Calendar"
        return (label if events else None), events
    except Exception:
        return None, []


async def sync_live_data(timeout_seconds: float = 8.5) -> dict[str, Any]:
    """Menarik berita keuangan RSS & kalender ekonomi JSON secara paralel (live & cepat).

    - Menghapus data sample begitu data live berhasil masuk.
    - Deduplikasi otomatis berita mirip lintas portal.
    - Upsert angka Actual/Forecast kalender ekonomi.
    - Auto-prune berita lawas > news_retention_days.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/rss+xml, application/xml, application/json, text/xml;q=0.9, */*;q=0.8",
    }

    async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=True, headers=headers) as client:
        async def _safe_rss(cfg: dict[str, str]):
            try:
                return await asyncio.wait_for(_fetch_single_rss(client, cfg), timeout=timeout_seconds)
            except Exception:
                return None, []

        async def _safe_cal(url: str):
            try:
                return await asyncio.wait_for(_fetch_single_calendar(client, url), timeout=timeout_seconds)
            except Exception:
                return None, []

        rss_tasks = [_safe_rss(cfg) for cfg in settings.rss_feeds]
        cal_tasks = [_safe_cal(url) for url in settings.economic_calendar_urls]
        rss_results, cal_results = await asyncio.gather(
            asyncio.gather(*rss_tasks),
            asyncio.gather(*cal_tasks),
        )

    fetched_news: list[dict[str, Any]] = []
    fetched_events: list[dict[str, Any]] = []
    active_sources: list[str] = []

    for src_name, items in rss_results:
        if src_name:
            active_sources.append(src_name)
        fetched_news.extend(items)

    for cal_name, evs in cal_results:
        if cal_name:
            active_sources.append(cal_name)
        fetched_events.extend(evs)

    news_added = 0
    duplicates_skipped = 0
    events_added = 0
    events_updated = 0

    if fetched_news:
        _clear_sample_data_if_live_ready(has_live_news=True, has_live_events=False)
        news_added, duplicates_skipped = _upsert_news_items(fetched_news, deduplicate=True)
        _prune_stale_news()

    if fetched_events:
        _clear_sample_data_if_live_ready(has_live_news=False, has_live_events=True)
        events_added, events_updated = _upsert_calendar_events(fetched_events)

    now_iso = datetime.now(timezone.utc).isoformat()
    if active_sources:
        mode = "live"
        message = (
            f"Sinkronisasi live berhasil dari {len(active_sources)} sumber aktif "
            f"({news_added} berita baru, {events_added} event baru, {events_updated} event diperbarui)."
        )
    else:
        seed_res = seed_sample_data_if_empty()
        mode = "fallback-local"
        news_added += seed_res["news_added"]
        events_added += seed_res["events_added"]
        message = (
            "Sumber eksternal tidak dapat dijangkau (offline/dibatasi). "
            "Sistem tetap menggunakan dataset lokal yang tersedia."
        )

    LAST_SYNC_STATE.update(
        {
            "last_synced_at": now_iso,
            "mode": mode,
            "active_sources": active_sources,
            "news_added": news_added,
            "events_added": events_added,
            "events_updated": events_updated,
            "duplicates_skipped": duplicates_skipped,
        }
    )

    return {
        "news_added": news_added,
        "events_added": events_added,
        "events_updated": events_updated,
        "active_sources": active_sources,
        "mode": mode,
        "message": message,
        "synced_at": now_iso,
    }
