import json
import re
from datetime import datetime, timezone
from typing import Any

from app.database import db_cursor, parse_json_field

# Pola deteksi mata uang yang presisi (menghindari false-positive "Australian/Canadian/New Zealand dollar" -> USD)
CURRENCY_PATTERNS: dict[str, list[str]] = {
    "USD": [
        r"\busd\b", r"\bu\.s\.\s*dollar\b", r"\bus\s+dollar\b", r"\bgreenback\b", r"\bdxy\b",
        r"\bfed\b", r"\bfederal reserve\b", r"\bfomc\b", r"\bpowell\b", r"\bus treasury\b",
        r"\btreasury yields?\b", r"\btreasuries\b", r"\bnonfarm\b", r"\bnfp\b", r"\bus cpi\b",
        r"\bus pce\b", r"\bus ppi\b", r"\bus retail sales\b", r"\bwall street\b",
        r"\bus\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(?:cpi|ppi|pce|gdp|jobs|retail)\b",
    ],
    "EUR": [
        r"\beur\b", r"\beuro\b", r"\beurozone\b", r"\becb\b", r"\blagarde\b",
        r"\bgermany\b", r"\bgerman\b", r"\beuropean central bank\b",
    ],
    "GBP": [
        r"\bgbp\b", r"\bpound\b", r"\bsterling\b", r"\bboe\b", r"\bbank of england\b",
        r"\bbailey\b", r"\buk cpi\b", r"\buk gdp\b", r"\buk inflation\b", r"\bbritain\b", r"\bgilt\b",
    ],
    "JPY": [
        r"\bjpy\b", r"\byen\b", r"\bboj\b", r"\bbank of japan\b", r"\bueda\b",
        r"\btokyo\b", r"\bjapan\b", r"\bjapanese\b",
    ],
    "XAU": [
        r"\bxau\b", r"\bgold\b", r"\bemas\b", r"\bbullion\b", r"\bprecious metals?\b",
    ],
    "AUD": [
        r"\baud\b", r"\baussie\b", r"\brba\b", r"\baustralia\b", r"\baustralian dollar\b",
    ],
    "CAD": [
        r"\bcad\b", r"\bloonie\b", r"\bboc\b", r"\bbank of canada\b", r"\bcanada\b",
        r"\bcanadian\b", r"\bcanadian dollar\b",
    ],
    "CHF": [
        r"\bchf\b", r"\bswiss franc\b", r"\bfranc\b", r"\bsnb\b", r"\bswiss\b", r"\bswitzerland\b",
    ],
    "NZD": [
        r"\bnzd\b", r"\bkiwi\b", r"\brbnz\b", r"\bnew zealand\b", r"\bnew zealand dollar\b",
    ],
    "IDR": [
        r"\bidr\b", r"\brupiah\b", r"\bindonesian rupiah\b", r"\bbank indonesia\b",
        r"\bbi rate\b", r"\bkurs rupiah\b", r"\busd/idr\b", r"\busdidr\b",
    ],
}

# Leksikon sentimen finansial & forex yang komprehensif (termasuk bentuk plural/verb news headlines)
BULLISH_WORDS: dict[str, float] = {
    "rally": 0.5, "rallies": 0.5, "rallying": 0.45,
    "surge": 0.55, "surges": 0.55, "surging": 0.5,
    "soar": 0.55, "soars": 0.55, "soaring": 0.5,
    "climb": 0.4, "climbs": 0.4, "climbing": 0.35,
    "rise": 0.35, "rises": 0.35, "rising": 0.35,
    "gain": 0.35, "gains": 0.35, "gaining": 0.35,
    "advance": 0.35, "advances": 0.35, "advancing": 0.35,
    "rebound": 0.4, "rebounds": 0.4, "rebounding": 0.35,
    "recover": 0.35, "recovers": 0.35, "recovery": 0.35,
    "bounce": 0.35, "bounces": 0.35,
    "bullish": 0.6, "bulls": 0.45,
    "hawkish": 0.45, "hike": 0.3, "hikes": 0.3,
    "strong": 0.3, "stronger": 0.4, "strength": 0.4, "strengthens": 0.45, "strengthen": 0.4,
    "firm": 0.3, "firms": 0.3, "firmer": 0.35,
    "beat": 0.4, "beats": 0.45, "outperforms": 0.45, "exceeds": 0.4,
    "accelerate": 0.35, "accelerates": 0.35,
    "resilient": 0.4, "robust": 0.4, "solid": 0.35, "upbeat": 0.4,
    "optimism": 0.35, "optimistic": 0.35,
    "upside": 0.4, "higher": 0.3, "highs": 0.3, "peak": 0.25,
    "jump": 0.45, "jumps": 0.45, "breakout": 0.45,
    "boost": 0.35, "boosts": 0.35, "boosted": 0.35, "lifts": 0.35, "lift": 0.3,
    "support": 0.25, "supported": 0.3, "supports": 0.3,
    "demand": 0.3, "buying": 0.3, "revive": 0.3, "revives": 0.3,
    "menguat": 0.45, "naik": 0.35, "positif": 0.35, "perkasa": 0.45, "menguatnya": 0.4, "rebound": 0.4,
}

BEARISH_WORDS: dict[str, float] = {
    "drop": -0.45, "drops": -0.45, "dropping": -0.4,
    "slump": -0.55, "slumps": -0.55, "slumping": -0.5,
    "plunge": -0.6, "plunges": -0.6, "plunging": -0.55,
    "fall": -0.4, "falls": -0.4, "falling": -0.4,
    "slip": -0.4, "slips": -0.4, "slipping": -0.35,
    "slide": -0.45, "slides": -0.45, "sliding": -0.4,
    "sink": -0.5, "sinks": -0.5, "tumble": -0.55, "tumbles": -0.55,
    "dip": -0.3, "dips": -0.3, "drifts": -0.25,
    "decline": -0.4, "declines": -0.4, "declining": -0.4,
    "depreciate": -0.45, "depreciates": -0.45,
    "bearish": -0.6, "bears": -0.45,
    "dovish": -0.45,
    "weak": -0.35, "weaker": -0.4, "weakness": -0.4, "weakens": -0.45, "weaken": -0.4,
    "soft": -0.3, "softer": -0.35, "softens": -0.35,
    "miss": -0.4, "misses": -0.45, "disappoints": -0.45,
    "slowdown": -0.45, "slows": -0.35, "contraction": -0.5,
    "recession": -0.6, "deficit": -0.35, "shock": -0.35, "shocks": -0.35,
    "downside": -0.4, "lower": -0.3, "lows": -0.3,
    "pressure": -0.35, "pressured": -0.4, "pressures": -0.35,
    "weigh": -0.3, "weighs": -0.35, "weighed": -0.35,
    "selloff": -0.55, "sell-off": -0.55, "selling": -0.35,
    "retreat": -0.4, "retreats": -0.4, "pullback": -0.3,
    "loss": -0.35, "losses": -0.4, "loses": -0.4,
    "risk": -0.2, "risks": -0.2, "fears": -0.4, "concerns": -0.35, "worries": -0.35,
    "headwinds": -0.35, "drag": -0.3, "cuts": -0.25,
    "melemah": -0.45, "turun": -0.35, "tertekan": -0.4, "anjlok": -0.55, "ambruk": -0.55,
    "merosot": -0.45, "koreksi": -0.3, "pelemahan": -0.4, "lesu": -0.35, "terkoreksi": -0.35,
}

CATALYST_KEYWORDS: list[str] = [
    "inflation", "cpi", "pce", "ppi", "interest rate", "rate cut", "rate hike",
    "hawkish", "dovish", "nfp", "payroll", "unemployment", "gdp",
    "pmi", "yield", "treasury", "safe-haven", "geopolitical", "tariff",
    "fed", "ecb", "boj", "boe", "rba", "boc", "gold", "intervention", "recession", "retail sales",
]


def detect_currencies(text: str) -> list[str]:
    lowered = text.lower()
    detected: list[str] = []

    # 1. Deteksi pasangan forex langsung seperti EUR/USD, XAU/USD, USD/JPY, GBP/USD, USD/IDR
    pair_matches = re.findall(
        r"\b(eur|usd|gbp|jpy|xau|aud|cad|chf|nzd|idr)[/\s-](eur|usd|gbp|jpy|xau|aud|cad|chf|nzd|idr)\b",
        lowered,
    )
    for base, quote in pair_matches:
        for code in (base.upper(), quote.upper()):
            if code not in detected:
                detected.append(code)

    # Juga deteksi format tanpa slash seperti EURUSD, XAUUSD, USDJPY, USDIDR
    compact_pairs = re.findall(
        r"\b(eurusd|usdjpy|gbpusd|xauusd|audusd|usdcad|usdchf|nzdusd|usdidr|eurgbp|eurjpy|gbpjpy|audjpy)\b",
        lowered,
    )
    for pair in compact_pairs:
        for code in (pair[:3].upper(), pair[3:].upper()):
            if code not in detected:
                detected.append(code)

    # 2. Deteksi berbasis pola spesifik per mata uang
    for code, patterns in CURRENCY_PATTERNS.items():
        if code in detected:
            continue
        for pat in patterns:
            if re.search(pat, lowered):
                detected.append(code)
                break

    # 3. Tangani kata "dollar" tunggal (hanya jika BUKAN "australian/canadian/new zealand dollar")
    if "USD" not in detected:
        cleaned_dollar = re.sub(
            r"\b(australian|canadian|new zealand|singapore|hong kong)\s+dollar\b",
            "",
            lowered,
        )
        if re.search(r"\bdollar\b", cleaned_dollar):
            detected.append("USD")

    return detected or ["GLOBAL"]


def analyze_article_text(title: str, summary: str, content: str = "") -> dict[str, Any]:
    # Judul diberi bobot lebih tinggi (2x) dibanding isi ringkasan
    combined = f"{title} {title} {summary} {content}"
    lowered = combined.lower()
    tokens = re.findall(r"[a-zA-Z0-9-]+", lowered)

    score = 0.0
    hits = 0
    for token in tokens:
        if token in BULLISH_WORDS:
            score += BULLISH_WORDS[token]
            hits += 1
        elif token in BEARISH_WORDS:
            score += BEARISH_WORDS[token]
            hits += 1

    if hits > 0:
        normalized = max(-1.0, min(1.0, score / max(1.4, hits * 0.55)))
    else:
        normalized = 0.0

    normalized = round(normalized, 2)
    if normalized >= 0.14:
        label = "bullish"
    elif normalized <= -0.14:
        label = "bearish"
    else:
        label = "neutral"

    currencies = detect_currencies(f"{title} {summary}")
    keywords = [kw for kw in CATALYST_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lowered)][:6]

    return {
        "currencies": currencies,
        "sentiment_label": label,
        "sentiment_score": normalized,
        "keywords": keywords,
    }


def reanalyze_all_stored_articles() -> int:
    """Memperbarui tag mata uang, sentimen, dan kata kunci seluruh berita yang tersimpan di DB."""
    updated = 0
    with db_cursor() as cur:
        cur.execute("SELECT id, title, summary, content FROM news_articles")
        rows = [dict(r) for r in cur.fetchall()]
        for row in rows:
            res = analyze_article_text(row["title"], row["summary"], row.get("content", ""))
            cur.execute(
                """
                UPDATE news_articles
                SET currencies = ?, sentiment_label = ?, sentiment_score = ?, keywords = ?
                WHERE id = ?
                """,
                (
                    json.dumps(res["currencies"]),
                    res["sentiment_label"],
                    res["sentiment_score"],
                    json.dumps(res["keywords"]),
                    row["id"],
                ),
            )
            updated += 1
    return updated


def get_market_analytics(currency: str | None = None) -> dict[str, Any]:
    now_utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, title, summary, source, url, published_at, currencies, sentiment_label, sentiment_score, keywords
            FROM news_articles
            ORDER BY published_at DESC
            LIMIT 250
            """
        )
        article_rows = [dict(r) for r in cur.fetchall()]

        # Ambil seluruh agenda kalender MENDATANG agar hitungan akurat & tidak terpotong
        cur.execute(
            """
            SELECT id, title, country, event_date, impact, forecast, previous, actual
            FROM economic_events
            WHERE event_date >= ?
            ORDER BY CASE LOWER(impact) WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, event_date ASC
            """,
            (now_utc_str,),
        )
        upcoming_events = [dict(r) for r in cur.fetchall()]

    target_currency = currency.upper().strip() if currency else None
    filtered_articles: list[dict[str, Any]] = []
    for row in article_rows:
        row["currencies"] = parse_json_field(row["currencies"], [])
        row["keywords"] = parse_json_field(row["keywords"], [])
        if not target_currency or target_currency in row["currencies"]:
            filtered_articles.append(row)

    # Untuk Emas (XAU), tampilkan juga event High Impact USD sebagai katalis kalender terkait
    if target_currency == "XAU":
        filtered_events = [e for e in upcoming_events if e["country"].upper() in ("XAU", "USD")]
    elif target_currency:
        filtered_events = [e for e in upcoming_events if e["country"].upper() == target_currency]
    else:
        filtered_events = upcoming_events

    dist = {"bullish": 0, "bearish": 0, "neutral": 0}
    total_score = 0.0
    catalyst_counts: dict[str, int] = {}

    for art in filtered_articles:
        lbl = art["sentiment_label"]
        dist[lbl] = dist.get(lbl, 0) + 1
        total_score += float(art["sentiment_score"] or 0.0)
        for kw in art["keywords"]:
            catalyst_counts[kw] = catalyst_counts.get(kw, 0) + 1

    avg_score = round(total_score / len(filtered_articles), 2) if filtered_articles else 0.0
    if avg_score >= 0.14:
        overall_sentiment = "Bullish"
    elif avg_score <= -0.14:
        overall_sentiment = "Bearish"
    else:
        overall_sentiment = "Mixed / Neutral"

    tracked_currencies = ["USD", "EUR", "GBP", "JPY", "XAU", "AUD", "CAD", "CHF", "NZD"]
    if target_currency and target_currency in tracked_currencies:
        tracked_currencies = [target_currency]

    currency_stats: list[dict[str, Any]] = []
    for code in tracked_currencies:
        rel_arts = [a for a in article_rows if code in a["currencies"]]
        cal_match_codes = {"USD", "XAU"} if code == "XAU" else {code}
        rel_events = [
            e for e in upcoming_events
            if e["country"].upper() in cal_match_codes and e["impact"].lower() == "high"
        ]
        if not rel_arts and not rel_events and not target_currency:
            continue

        b_cnt = sum(1 for a in rel_arts if a["sentiment_label"] == "bullish")
        be_cnt = sum(1 for a in rel_arts if a["sentiment_label"] == "bearish")
        n_cnt = sum(1 for a in rel_arts if a["sentiment_label"] == "neutral")
        c_avg = (
            round(sum(float(a["sentiment_score"] or 0.0) for a in rel_arts) / len(rel_arts), 2)
            if rel_arts
            else 0.0
        )

        if c_avg >= 0.14:
            bias = "Bullish"
        elif c_avg <= -0.14:
            bias = "Bearish"
        else:
            bias = "Neutral"

        currency_stats.append(
            {
                "currency": code,
                "article_count": len(rel_arts),
                "bullish_count": b_cnt,
                "bearish_count": be_cnt,
                "neutral_count": n_cnt,
                "average_score": c_avg,
                "bias": bias,
                "high_impact_events": len(rel_events),
                "latest_headline": rel_arts[0]["title"] if rel_arts else None,
            }
        )

    currency_stats.sort(key=lambda x: (x["article_count"], x["high_impact_events"]), reverse=True)

    top_catalysts = [
        {"keyword": k.upper() if len(k) <= 3 else k.title(), "mentions": v}
        for k, v in sorted(catalyst_counts.items(), key=lambda item: item[1], reverse=True)[:8]
    ]

    high_impact_count = sum(1 for e in filtered_events if e["impact"].lower() == "high")

    recent_articles_out = [
        {
            "id": a["id"],
            "title": a["title"],
            "source": a["source"],
            "url": a["url"],
            "published_at": a["published_at"],
            "currencies": a["currencies"],
            "sentiment_label": a["sentiment_label"],
            "sentiment_score": a["sentiment_score"],
        }
        for a in filtered_articles[:6]
    ]

    upcoming_events_out = [
        {
            "id": e["id"],
            "title": e["title"],
            "country": e["country"],
            "event_date": e["event_date"],
            "impact": e["impact"],
            "forecast": e["forecast"],
            "previous": e["previous"],
        }
        for e in filtered_events[:6]
    ]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "selected_currency": target_currency or "ALL",
        "total_articles": len(filtered_articles),
        "total_events": len(filtered_events),
        "high_impact_events_count": high_impact_count,
        "overall_sentiment": overall_sentiment,
        "overall_score": avg_score,
        "sentiment_distribution": dist,
        "currencies": currency_stats,
        "top_catalysts": top_catalysts,
        "recent_articles": recent_articles_out,
        "upcoming_events": upcoming_events_out,
        "llm_status": "pure-rag",
    }
