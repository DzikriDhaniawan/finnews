import re
from datetime import datetime, timezone
from typing import Any

from app.database import db_cursor, parse_json_field
from app.services.analyzer import detect_currencies

# Pemetaan kata kunci Bahasa Indonesia -> Inggris agar retrieval lintas bahasa akurat
CROSS_LINGUAL_EXPANSION: dict[str, list[str]] = {
    "emas": ["gold", "xau", "bullion", "safe-haven"],
    "dolar": ["dollar", "usd", "fed", "dxy"],
    "dollar": ["usd", "fed", "dxy", "treasury"],
    "euro": ["eur", "ecb", "eurozone"],
    "yen": ["jpy", "boj", "japan"],
    "pound": ["gbp", "sterling", "boe", "uk"],
    "franc": ["chf", "swiss", "snb"],
    "aussie": ["aud", "rba", "australia"],
    "loonie": ["cad", "boc", "canada", "oil"],
    "rupiah": ["idr", "rupiah", "bank indonesia", "kurs"],
    "idr": ["idr", "rupiah", "bank indonesia"],
    "suku": ["rate", "interest", "fed", "ecb", "boj", "boe"],
    "bunga": ["rate", "interest", "cut", "hike", "hawkish", "dovish"],
    "inflasi": ["inflation", "cpi", "pce"],
    "tenaga": ["payroll", "nfp", "employment", "unemployment", "labor"],
    "kerja": ["payroll", "nfp", "employment", "labor"],
    "pengangguran": ["unemployment", "payroll", "labor"],
    "resesi": ["recession", "slowdown", "gdp"],
    "ekonomi": ["gdp", "pmi", "economy", "growth", "inflation"],
    "minyak": ["oil", "crude", "wti", "cad"],
    "sentimen": ["bullish", "bearish", "hawkish", "dovish", "sentiment"],
    "naik": ["rally", "climb", "surge", "gain", "higher", "rebound"],
    "menguat": ["rally", "climb", "surge", "gain", "stronger", "rebound"],
    "turun": ["drop", "fall", "decline", "retreat", "weaker", "slump", "pressure"],
    "melemah": ["drop", "fall", "decline", "retreat", "weaker", "pressure"],
    "tertekan": ["pressure", "downside", "bearish", "decline", "retreat"],
    "intervensi": ["intervention", "boj", "jpy", "yen"],
    "obligasi": ["treasury", "yield", "gilt"],
    "geopolitik": ["geopolitical", "safe-haven", "gold"],
    "tarif": ["tariff", "trade"],
    "bank": ["fed", "ecb", "boe", "boj", "rba", "boc", "snb", "central"],
    "sentral": ["fed", "ecb", "boe", "boj", "rba", "boc", "snb", "central"],
}

GREETING_PATTERNS = [
    r"^(halo|hai|hello|hi|pagi|siang|sore|malam|assalamualaikum)\b",
    r"\b(siapa kamu|kamu siapa|bisa apa|bantu apa|fitur apa)\b",
]

COMPARE_HINTS = [
    "bandingkan", "perbandingan", "dibanding", "compare", "versus", " vs ", "lebih kuat",
    "mana yang lebih", "beda antara",
]

CAUSE_HINTS = [
    "kenapa", "mengapa", "penyebab", "alasan", "faktor", "pemicu", "gara-gara",
    "apa yang menyebabkan", "kok bisa", "why", "cause", "driver",
    "dampak", "pengaruh", "efek", "imbas", "akibat",
]

CALENDAR_HINTS = [
    "kalender", "calendar", "jadwal", "schedule", "event", "acara", "rilis",
    "nfp", "cpi", "gdp", "fomc", "high impact", "berdampak tinggi", "minggu ini",
    "besok", "forecast", "previous", "agenda", "kapan", "jam berapa", "berapa forecast",
    "keputusan suku bunga", "bank rate", "policy rate", "refinancing rate",
    "perkiraan", "konsensus", "core retail", "retail sales", "jobless", "philly", "home sales",
    "akan datang", "yang rilis", "yg rilis", "keluar hari ini", "keluar besok", "nanti rilis",
]

EVENT_ANALYSIS_HINTS = [
    "bad or good", "good or bad", "bagus atau buruk", "baik atau buruk", "positif atau negatif",
    "prediksi", "prediksinya", "diperkirakan", "hasilnya gimana", "hasilnya bagaimana",
    "bagaimana informasi", "jelaskan", "dampak", "dampaknya", "pengaruh", "pengaruhnya",
    "berdasarkan berita", "analisis", "analisa", "prospek", "efeknya", "imbasnya", "menguat atau melemah",
]

FOLLOWUP_CUES = {
    "dampaknya", "efeknya", "pengaruhnya", "imbasnya", "hasilnya", "perkiraannya", "prediksinya",
    "rilisnya", "jadwalnya", "waktunya", "sentimennya", "prospeknya", "penyebabnya", "alasannya",
    "faktornya", "arahnya", "itu", "tersebut", "tadi", "di atas", "sebelumnya", "lanjutannya",
    "kalau begitu", "lalu", "terus", "jadi", "berarti", "artinya", "bagaimana kalau", "gimana kalau",
    "bagaimana dengan", "gimana dengan", "kapan rilisnya", "jam berapa rilisnya", "berapa angkanya",
    "bad or good", "good or bad", "bagus atau buruk", "baik atau buruk", "menguat atau melemah",
    "naik atau turun", "untuk", "buat", "terhadap",
}
SENTIMENT_HINTS = [
    "sentimen", "prospek", "outlook", "arah", "tren", "trend", "bullish", "bearish",
    "bagaimana kondisi", "gimana kondisi", "analisis", "analisa", "peluang", "risiko",
    "kemana", "ke mana", "bakal naik", "bakal turun", "potensi", "prediksi", "pergerakan",
    "buy", "sell", "long", "short",
]

SUMMARY_HINTS = [
    "ringkas", "ringkasan", "rangkum", "rangkuman", "berita terbaru", "update terbaru",
    "kabar terbaru", "briefing", "sorotan", "headline", "ada berita apa",
]

# Kata kunci domain inti FinNews (keuangan, forex, makroekonomi, kalender ekonomi)
FINANCE_DOMAIN_TERMS = {
    "usd", "eur", "gbp", "jpy", "xau", "xag", "aud", "cad", "chf", "nzd", "idr", "cny",
    "dolar", "dollar", "euro", "yen", "pound", "poundsterling", "sterling", "franc", "aussie", "loonie", "kiwi", "rupiah",
    "emas", "gold", "perak", "silver", "bullion", "logam mulia", "minyak", "oil", "wti", "brent", "komoditas",
    "forex", "fx", "valas", "kurs", "pair", "mata uang", "currency", "trading", "trader", "broker", "pip", "pips",
    "keuangan", "finansial", "ekonomi", "economy", "makro", "macro", "pasar", "market", "saham", "indeks", "nasdaq", "sp500",
    "sentimen", "bullish", "bearish", "hawkish", "dovish", "volatilitas", "koreksi", "rebound", "breakout", "support", "resistance",
    "suku bunga", "bunga", "rate", "interest", "inflasi", "inflation", "deflasi",
    "cpi", "ppi", "pce", "nfp", "payroll", "gdp", "pdb", "pmi", "retail sales", "core retail", "retail",
    "jobless", "claims", "philly", "ism", "ifo", "zew", "jolts", "adp", "uom", "michigan", "home sales",
    "durable goods", "trade balance", "current account", "manufacturing", "wholesale", "konsensus",
    "tenaga kerja", "pengangguran", "unemployment", "labor", "resesi", "recession",
    "obligasi", "bond", "yield", "treasury", "gilt", "intervensi", "intervention",
    "bank sentral", "central bank", "bank indonesia", "the fed", "fed", "fomc", "powell", "ecb", "lagarde",
    "boe", "bailey", "boj", "ueda", "rba", "boc", "snb", "rbnz", "bi rate",
    "kalender ekonomi", "economic calendar", "high impact", "medium impact", "berdampak tinggi",
    "forecast", "previous", "actual", "safe haven", "safe-haven", "geopolitik", "tarif", "tariff",
    "neraca", "ekspor", "impor", "moneter", "fiskal", "dxy",
}

# Kata kunci umum di luar topik untuk memblokir pertanyaan off-topic meski mengandung kata "berita/jadwal/analisis"
OFF_TOPIC_TERMS = {
    "cuaca", "hujan", "suhu", "iklim", "prakiraan cuaca",
    "resep", "masak", "memasak", "makanan", "minuman", "kuliner", "restoran",
    "sepak bola", "sepakbola", "bola", "timnas", "liga", "basket", "badminton", "olahraga", "pertandingan", "skor bola",
    "film", "movie", "bioskop", "anime", "manga", "drakor", "drama", "musik", "lagu", "konser", "kpop", "artis", "selebriti",
    "game", "gaming", "mlbb", "valorant", "pubg", "minecraft",
    "coding", "koding", "python", "javascript", "java", "react", "html", "css", "sql", "programming", "algoritma",
    "puisi", "cerpen", "pantun", "dongeng", "lirik", "terjemahkan",
    "obat", "penyakit", "dokter", "rumah sakit", "diet", "olahraga", "kesehatan", "sakit kepala",
    "wisata", "liburan", "hotel", "tiket pesawat", "pantai", "gunung",
    "pacar", "jodoh", "cinta", "percintaan", "horoskop", "zodiak",
    "matematika", "fisika", "kimia", "biologi", "sejarah", "penemu",
}

# Kata inti fitur aplikasi FinNews (hanya valid jika TIDAK mengandung kata off-topic seperti timnas/film/cuaca)
APP_CORE_REQUEST_TERMS = {
    "berita", "news", "rilis", "jadwal", "kalender", "calendar", "agenda", "event",
    "briefing", "ringkasan", "rangkuman", "headline", "sorotan",
}

GENERIC_FINNEWS_REQUESTS = (
    "berita terbaru", "berita hari ini", "update hari ini", "kabar terbaru",
    "jadwal minggu ini", "jadwal hari ini", "kalender minggu ini", "kalender hari ini",
    "ringkasan hari ini", "briefing hari ini", "apa yang terjadi hari ini",
)


def _has_term(text: str, terms: set[str]) -> bool:
    for term in terms:
        if " " in term or "-" in term:
            if term in text:
                return True
        else:
            if re.search(rf"\b{re.escape(term)}\b", text):
                return True
    return False


def _matches_known_calendar_event(q_low: str) -> bool:
    """Cek apakah pertanyaan menyebut indikator yang benar-benar ada di tabel kalender ekonomi live."""
    tokens = [
        t for t in re.findall(r"[a-zA-Z]{4,}", q_low)
        if t not in {
            "yang", "akan", "pada", "dari", "untuk", "dengan", "tentang", "bagaimana",
            "gimana", "berapa", "kapan", "hari", "minggu", "bulan", "tahun", "bentar",
            "lagi", "rilis", "perkiraan", "prediksi", "berita", "beria", "jadwal",
            "kalender", "hari", "besok", "kemarin", "nanti", "sekarang", "terbaru",
            "adalah", "apakah", "tolong", "jelaskan", "kasih", "tahu", "siapa", "penemu",
            "cuaca", "jakarta", "resep", "timnas", "indonesia", "kode", "python",
        }
    ]
    if not tokens:
        return False
    try:
        with db_cursor() as cur:
            cur.execute("SELECT DISTINCT LOWER(title) AS t FROM economic_events")
            titles = [r["t"] for r in cur.fetchall()]
        for title in titles:
            # Cocok jika minimal 2 token cocok (misal "core" + "retail") atau 1 token unik >= 6 huruf cocok tepat
            matched = [tok for tok in tokens if re.search(rf"\b{re.escape(tok)}\b", title)]
            if len(matched) >= 2 or any(len(m) >= 6 for m in matched):
                return True
    except Exception:
        return False
    return False


def analyze_user_query(query: str, currency_filter: str | None = None) -> dict[str, Any]:
    q = query.strip()
    q_low = q.lower()

    # 1. Deteksi pasangan forex (baik dengan pemisah seperti XAU/USD maupun menyatu seperti xauusd, eurusd, gbpjpy)
    explicit_currencies: list[str] = []
    if currency_filter and currency_filter.upper() != "ALL":
        explicit_currencies.append(currency_filter.upper())

    pair_mentions = re.findall(
        r"\b(eur|usd|gbp|jpy|xau|xag|aud|cad|chf|nzd|idr|cny)[/\s-]?(eur|usd|gbp|jpy|xau|xag|aud|cad|chf|nzd|idr|cny)\b",
        q_low,
    )
    mentioned_pairs: list[str] = []
    for base, quote in pair_mentions:
        if base == quote:
            continue
        pair_label = f"{base.upper()}/{quote.upper()}"
        if pair_label not in mentioned_pairs:
            mentioned_pairs.append(pair_label)
        for c in (base.upper(), quote.upper()):
            if c not in explicit_currencies:
                explicit_currencies.append(c)

    # Bersihkan frasa "dolar kanada / dolar australia / dolar selandia baru" sebelum deteksi alias USD
    q_low_for_usd = re.sub(
        r"\b(dolar|dollar)\s+(kanada|canada|australia|selandia baru|new zealand|singapura|hong kong)\b",
        "",
        q_low,
    )
    q_low_for_usd = re.sub(
        r"\b(australian|canadian|new zealand|singapore|hong kong)\s+(dollar|dolar)\b",
        "",
        q_low_for_usd,
    )

    currency_aliases: dict[str, list[str]] = {
        "USD": ["usd", "dolar as", "us dollar", "dolar", "dollar", "greenback", "dxy", "fed", "fomc", "powell", "nfp", "amerika"],
        "EUR": ["eur", "euro", "ecb", "lagarde", "eropa", "eurozone", "jerman"],
        "GBP": ["gbp", "pound", "poundsterling", "sterling", "boe", "inggris", "uk"],
        "JPY": ["jpy", "yen", "boj", "ueda", "jepang", "japan"],
        "XAU": ["xau", "emas", "gold", "bullion", "logam mulia"],
        "AUD": ["aud", "aussie", "rba", "australia", "dolar australia"],
        "CAD": ["cad", "loonie", "boc", "kanada", "canada", "dolar kanada", "minyak"],
        "CHF": ["chf", "franc", "snb", "swiss"],
        "NZD": ["nzd", "kiwi", "rbnz", "selandia baru", "new zealand", "dolar selandia baru"],
        "IDR": ["idr", "rupiah", "bank indonesia", "bi rate", "kurs rupiah"],
    }

    for code, aliases in currency_aliases.items():
        if code in explicit_currencies:
            continue
        target_text = q_low_for_usd if code == "USD" else q_low
        for alias in aliases:
            if " " in alias:
                if alias in target_text:
                    explicit_currencies.append(code)
                    break
            elif re.search(rf"\b{re.escape(alias)}\b", target_text):
                explicit_currencies.append(code)
                break

    # 2. Evaluasi sinyal domain vs off-topic SETELAH deteksi pair & mata uang
    # Nama negara umum (misal "inggris" pada "liga inggris" atau "jepang" pada "anime jepang")
    # tidak boleh mengalahkan sinyal off-topic jika tidak ada istilah finansial/kode mata uang murni.
    has_off_topic = _has_term(q_low, OFF_TOPIC_TERMS)
    has_calendar_event_hit = (not has_off_topic) and _matches_known_calendar_event(q_low)
    has_app_core_request = (not has_off_topic) and (
        _has_term(q_low, APP_CORE_REQUEST_TERMS)
        or any(phrase in q_low for phrase in GENERIC_FINNEWS_REQUESTS)
    )
    has_strict_finance_signal = (
        bool(mentioned_pairs)
        or _has_term(q_low, FINANCE_DOMAIN_TERMS)
        or has_calendar_event_hit
    )
    has_currency_or_pair = bool(mentioned_pairs or explicit_currencies)
    has_finance_signal = has_strict_finance_signal or (has_currency_or_pair and not has_off_topic)

    is_greeting = (
        not has_finance_signal
        and not has_app_core_request
        and not has_off_topic
        and any(re.search(pat, q_low) for pat in GREETING_PATTERNS)
    )

    # Deteksi ketat out-of-domain:
    # - Jika ada kata off-topic & tidak ada sinyal finansial/pair ketat -> tolak
    # - Jika tidak ada sinyal finansial/pair, bukan sapaan, dan bukan permintaan inti berita/jadwal/rilis -> tolak
    is_out_of_domain = (
        (has_off_topic and not has_strict_finance_signal)
        or (
            not is_greeting
            and not has_finance_signal
            and not has_app_core_request
        )
    )

    wants_compare = any(h in q_low for h in COMPARE_HINTS)
    wants_cause = any(h in q_low for h in CAUSE_HINTS)
    wants_calendar = any(h in q_low for h in CALENDAR_HINTS)
    wants_sentiment = any(h in q_low for h in SENTIMENT_HINTS)
    wants_summary = any(h in q_low for h in SUMMARY_HINTS)
    wants_event_analysis = any(h in q_low for h in EVENT_ANALYSIS_HINTS)
    wants_news_explicit = any(k in q_low for k in ("berita", "news", "beria", "informasi", "data lainnya"))

    # Tentukan question style utama untuk penyusunan narasi yang kontekstual
    if is_greeting:
        question_style = "greeting"
        retrieval_intent = "none"
    elif is_out_of_domain:
        question_style = "out_of_domain"
        retrieval_intent = "none"
    elif wants_compare:
        question_style = "comparison"
        retrieval_intent = "hybrid"
    elif has_calendar_event_hit and (wants_event_analysis or wants_news_explicit or wants_cause or wants_sentiment):
        # User menanyakan analisis/prediksi/dampak (good/bad) dari indikator ekonomi spesifik ->
        # WAJIB ambil KEDUANYA (event kalender + berita live terkait)!
        question_style = "event_analysis"
        retrieval_intent = "hybrid"
    elif wants_cause:
        question_style = "cause_analysis"
        retrieval_intent = "hybrid"
    elif wants_calendar and (has_calendar_event_hit or not (wants_sentiment or wants_summary)):
        question_style = "calendar_focus"
        retrieval_intent = "calendar"
    elif wants_summary and not wants_sentiment:
        question_style = "news_summary"
        retrieval_intent = "hybrid" if wants_calendar else "news"
    elif wants_sentiment:
        question_style = "sentiment_outlook"
        retrieval_intent = "hybrid"
    else:
        question_style = "general_qa"
        retrieval_intent = "hybrid"

    high_impact_only = any(
        k in q_low for k in ("high impact", "berdampak tinggi", "penting", "besar", "utama")
    )
    wants_past_events = any(
        k in q_low for k in ("kemarin", "sudah rilis", "telah rilis", "yang lalu", "yesterday", "released")
    )

    return {
        "question_style": question_style,
        "retrieval_intent": retrieval_intent,
        "explicit_currencies": explicit_currencies,
        "mentioned_pairs": mentioned_pairs,
        "high_impact_only": high_impact_only,
        "wants_calendar": wants_calendar,
        "wants_past_events": wants_past_events,
    }


def _extract_search_terms(query: str) -> list[str]:
    raw_tokens = re.findall(r"[a-zA-Z0-9]{2,}", query.lower())
    stop_words = {
        "yang", "dan", "atau", "dari", "untuk", "pada", "dengan", "tentang", "seputar",
        "bagaimana", "gimana", "apa", "saja", "ada", "hari", "ini", "minggu", "tolong",
        "berikan", "jelaskan", "ceritakan", "coba", "dong", "nih", "ya", "kah", "apakah",
        "saat", "sekarang", "terbaru", "kondisi", "bagus", "tidak", "bisa", "mau", "tahu",
        "the", "and", "for", "with", "what", "how", "about", "today", "this", "week",
    }
    expanded: list[str] = []
    for tok in raw_tokens:
        if tok in stop_words:
            continue
        if tok not in expanded:
            expanded.append(tok)
        # Pecah pair tanpa slash seperti xauusd -> xau, usd, gold, dollar
        pair_m = re.match(
            r"^(eur|usd|gbp|jpy|xau|xag|aud|cad|chf|nzd)(eur|usd|gbp|jpy|xau|xag|aud|cad|chf|nzd)$",
            tok,
        )
        if pair_m:
            for part in pair_m.groups():
                if part not in expanded:
                    expanded.append(part)
                if part == "xau" and "gold" not in expanded:
                    expanded.append("gold")
                if part == "usd" and "dollar" not in expanded:
                    expanded.append("dollar")
        for mapped in CROSS_LINGUAL_EXPANSION.get(tok, []):
            if mapped not in expanded:
                expanded.append(mapped)
    return expanded[:16]


def _compute_recency_boost(published_at: str) -> tuple[float, float | None]:
    """Memberi bonus kesegaran waktu (time-decay) agar berita paling baru diprioritaskan."""
    if not published_at:
        return 0.0, None
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_hours = max(0.0, (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600.0)
    except Exception:
        return 0.0, None

    if age_hours <= 3:
        boost = 4.0
    elif age_hours <= 12:
        boost = 3.0
    elif age_hours <= 24:
        boost = 2.0
    elif age_hours <= 72:
        boost = 1.0
    elif age_hours <= 168:
        boost = 0.0
    else:
        boost = -1.5
    return boost, round(age_hours, 1)


def _enrich_event_temporal_status(ev: dict[str, Any], now_utc: datetime) -> dict[str, Any]:
    raw_date = (ev.get("event_date") or "").replace(" UTC", "").strip()
    try:
        ev_dt = datetime.strptime(raw_date[:16], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        diff_hours = (ev_dt - now_utc).total_seconds() / 3600.0
    except Exception:
        ev["status"] = "upcoming"
        ev["relative_time"] = ""
        return ev

    if diff_hours < 0:
        ev["status"] = "released"
        passed_h = abs(diff_hours)
        if passed_h < 24:
            ev["relative_time"] = f"sudah rilis sekitar {max(1, int(round(passed_h)))} jam lalu"
        elif passed_h < 48:
            ev["relative_time"] = "sudah rilis kemarin"
        else:
            ev["relative_time"] = f"sudah rilis {int(passed_h // 24)} hari lalu"
    else:
        ev["status"] = "upcoming"
        if diff_hours < 1:
            ev["relative_time"] = "segera rilis (< 1 jam lagi)"
        elif diff_hours < 24:
            ev["relative_time"] = f"dalam ~{max(1, int(round(diff_hours)))} jam lagi"
        elif diff_hours < 48:
            ev["relative_time"] = "besok"
        else:
            ev["relative_time"] = f"dalam {int(diff_hours // 24)} hari lagi"
    return ev


def _score_article_relevance(
    article: dict[str, Any],
    search_terms: list[str],
    explicit_currencies: list[str],
    fts_rank: float | None = None,
) -> float:
    text = f"{article['title']} {article['summary']} {article['content']}".lower()
    term_hits = sum(1 for t in search_terms if t in text)

    # Jika user menyebut pair seperti XAU/USD atau EUR/USD, beri bobot ekstra
    # pada aset non-USD agar berita pair lain yang kebetulan mengandung USD tidak mendominasi
    non_usd_targets = [c for c in explicit_currencies if c != "USD"]
    primary_hits = sum(1 for c in non_usd_targets if c in article["currencies"])
    usd_hit = 1 if ("USD" in explicit_currencies and "USD" in article["currencies"]) else 0

    score = 0.0
    if non_usd_targets:
        score += primary_hits * 6.0
        score += usd_hit * 1.2
    else:
        score += usd_hit * 3.5

    score += term_hits * 2.4
    if fts_rank is not None:
        score += max(0.0, 4.0 - abs(fts_rank) * 0.2)

    recency_boost, age_hours = _compute_recency_boost(article.get("published_at", ""))
    article["recency_boost"] = recency_boost
    article["age_hours"] = age_hours
    score += recency_boost

    # Prioritaskan artikel live di atas sample jika masih ada sisa sample
    if "(Sample)" in (article.get("source") or ""):
        score -= 2.0

    return round(score, 2)


def _extract_previous_memory(history: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Mengambil konteks aktif terakhir (event ekonomi / mata uang / topik) dari riwayat percakapan."""
    if not history:
        return {}

    for turn in reversed(history[-6:]):
        if turn.get("role") != "assistant":
            continue
        ctx = turn.get("rag_context") or {}
        style = ctx.get("question_style") or ctx.get("intent")
        if style in ("greeting", "out_of_domain", None):
            continue

        prev_event = ctx.get("primary_event_title")
        prev_event_country = ctx.get("primary_event_country")
        raw_currs = ctx.get("explicit_currencies") or []
        prev_currs = [c for c in raw_currs if c and c.upper() != "GLOBAL"]
        prev_terms = ctx.get("search_terms") or []

        if prev_event or prev_currs:
            return {
                "prev_event_title": prev_event,
                "prev_event_country": prev_event_country,
                "prev_currencies": list(prev_currs),
                "prev_style": style,
                "prev_search_terms": list(prev_terms),
            }
    return {}


def retrieve_rag_context(
    query: str,
    currency_filter: str | None = None,
    top_k_news: int = 5,
    top_k_events: int = 5,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Pure Hybrid RAG Retriever dengan memori konteks percakapan multi-turn."""
    q_low = query.strip().lower()
    q_info = analyze_user_query(query, currency_filter=currency_filter)
    prev_mem = _extract_previous_memory(history)

    carried_context: dict[str, Any] = {}
    impact_target_currencies: list[str] = []

    # Resolusi konteks percakapan lanjutan (coreference) jika bukan off-topic eksplisit & bukan sapaan
    has_explicit_off_topic = _has_term(q_low, OFF_TOPIC_TERMS)
    has_followup_cue = _has_term(q_low, FOLLOWUP_CUES)
    is_short_followup = len(q_low.split()) <= 9 and (
        has_followup_cue or q_info["question_style"] in ("cause_analysis", "calendar_focus", "sentiment_outlook", "out_of_domain")
    )

    if prev_mem and not has_explicit_off_topic and q_info["question_style"] != "greeting":
        prev_event_title = prev_mem.get("prev_event_title")
        prev_event_country = prev_mem.get("prev_event_country")
        prev_currencies = prev_mem.get("prev_currencies") or []
        new_has_own_event = _matches_known_calendar_event(q_low)

        # KASUS 1: Turn sebelumnya membahas event ekonomi spesifik (misal Core Retail Sales),
        # lalu user bertanya lanjut: "apa dampaknya untuk usd?", "efeknya buat emas?", "kapan rilisnya?", "bagus atau buruk?"
        wants_event_followup = (
            bool(prev_event_title)
            and not new_has_own_event
            and (
                has_followup_cue
                or any(k in q_low for k in ("dampak", "pengaruh", "efek", "kapan", "jam berapa", "hasil", "prediksi", "perkiraan", "bad", "good"))
            )
            and q_info["question_style"] != "comparison"
        )

        if wants_event_followup:
            impact_target_currencies = list(q_info["explicit_currencies"])
            carried_context = {
                "type": "event",
                "event_title": prev_event_title,
                "event_country": prev_event_country,
                "impact_target_currencies": impact_target_currencies,
            }
            # Pastikan negara event sebelumnya tetap terambil untuk kalender
            if prev_event_country and prev_event_country not in q_info["explicit_currencies"]:
                q_info["explicit_currencies"] = [prev_event_country] + q_info["explicit_currencies"]

            is_pure_time_ask = (
                any(k in q_low for k in ("kapan", "jam berapa", "tanggal berapa"))
                and not any(k in q_low for k in ("dampak", "pengaruh", "efek", "bad", "good", "bagus", "buruk", "prediksi"))
            )
            q_info["question_style"] = "calendar_focus" if is_pure_time_ask else "event_analysis"
            q_info["retrieval_intent"] = "calendar" if is_pure_time_ask else "hybrid"

        # KASUS 2: Turn sebelumnya membahas mata uang tertentu (misal EUR/USD atau IDR),
        # lalu user bertanya lanjutan tanpa mengulang nama mata uangnya (misal "ada jadwal penting apa?", "sentimennya gimana?")
        elif prev_currencies and not q_info["explicit_currencies"] and is_short_followup:
            q_info["explicit_currencies"] = list(prev_currencies)
            carried_context = {
                "type": "currency",
                "currencies": list(prev_currencies),
            }
            if q_info["question_style"] == "out_of_domain":
                if any(k in q_low for k in CALENDAR_HINTS):
                    q_info["question_style"] = "calendar_focus"
                    q_info["retrieval_intent"] = "calendar"
                elif any(k in q_low for k in CAUSE_HINTS):
                    q_info["question_style"] = "cause_analysis"
                    q_info["retrieval_intent"] = "hybrid"
                elif any(k in q_low for k in SENTIMENT_HINTS):
                    q_info["question_style"] = "sentiment_outlook"
                    q_info["retrieval_intent"] = "hybrid"
                else:
                    q_info["question_style"] = "general_qa"
                    q_info["retrieval_intent"] = "hybrid"

    intent = q_info["retrieval_intent"]
    explicit_currencies = q_info["explicit_currencies"]
    search_terms = _extract_search_terms(query)
    if carried_context.get("type") == "event" and carried_context.get("event_title"):
        event_tokens = _extract_search_terms(carried_context["event_title"])
        for tok in event_tokens:
            if tok not in search_terms:
                search_terms.append(tok)

    if intent == "none":
        note = (
            "Pertanyaan di luar cakupan domain keuangan/forex — retrieval dihentikan agar tidak menghasilkan konteks tidak relevan."
            if q_info["question_style"] == "out_of_domain"
            else "Percakapan sapaan — belum memerlukan retrieval basis data."
        )
        return {
            "intent": q_info["question_style"],
            "question_style": q_info["question_style"],
            "detected_currencies": [],
            "explicit_currencies": [],
            "mentioned_pairs": [],
            "primary_event_title": None,
            "primary_event_country": None,
            "carried_context": {},
            "search_terms": [],
            "news_count": 0,
            "events_count": 0,
            "news_items": [],
            "event_items": [],
            "citations": [],
            "context_text": note,
        }

    matched_news: list[dict[str, Any]] = []
    matched_events: list[dict[str, Any]] = []
    direct_currency_match_count = 0
    using_usd_proxy_only = False

    with db_cursor() as cur:
        # 1. Retrieve berita (FTS5 + re-ranking berbasis kecocokan mata uang & istilah)
        if intent in ("news", "hybrid"):
            fts_map: dict[int, float] = {}
            if search_terms:
                fts_query = " OR ".join(f'"{t}"' for t in search_terms)
                try:
                    cur.execute(
                        """
                        SELECT n.id, bm25(news_fts) AS rank_score
                        FROM news_fts
                        JOIN news_articles n ON n.id = news_fts.rowid
                        WHERE news_fts MATCH ?
                        ORDER BY rank_score ASC
                        LIMIT 30
                        """,
                        (fts_query,),
                    )
                    for r in cur.fetchall():
                        fts_map[r["id"]] = float(r["rank_score"])
                except Exception:
                    fts_map = {}

            cur.execute(
                """
                SELECT id, title, summary, content, source, url,
                       published_at, currencies, sentiment_label, sentiment_score, keywords
                FROM news_articles
                ORDER BY published_at DESC
                LIMIT 100
                """
            )
            all_recent = [dict(r) for r in cur.fetchall()]

            scored: list[dict[str, Any]] = []
            for row in all_recent:
                row["currencies"] = parse_json_field(row["currencies"], [])
                row["keywords"] = parse_json_field(row["keywords"], [])
                rel = _score_article_relevance(
                    row,
                    search_terms=search_terms,
                    explicit_currencies=explicit_currencies,
                    fts_rank=fts_map.get(row["id"]),
                )
                row["relevance_score"] = rel
                scored.append(row)

            # Untuk query perbandingan (misal EUR vs GBP), pastikan tiap mata uang terwakili
            if q_info["question_style"] == "comparison" and len(explicit_currencies) >= 2:
                picked_ids: set[int] = set()
                for code in explicit_currencies[:3]:
                    per_curr = [
                        r for r in scored
                        if code in r["currencies"] and r["id"] not in picked_ids
                    ]
                    per_curr.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                    for item in per_curr[:2]:
                        matched_news.append(item)
                        picked_ids.add(item["id"])
                if len(matched_news) < top_k_news:
                    rest = [r for r in scored if r["id"] not in picked_ids]
                    rest.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                    matched_news.extend(rest[: top_k_news - len(matched_news)])
            else:
                if explicit_currencies:
                    non_usd_targets = [c for c in explicit_currencies if c != "USD"]
                    if non_usd_targets and len(non_usd_targets) == 1:
                        # STRICT SCOPING: Hanya ambil berita mata uang fokus (misal IDR, GBP, JPY, XAU).
                        # Jangan pernah bocor ke berita mata uang lain (seperti AUD/GBP saat tanya IDR)!
                        focus_code = non_usd_targets[0]
                        primary_pool = [r for r in scored if focus_code in r["currencies"]]
                        primary_pool.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                        direct_currency_match_count = len(primary_pool)

                        # Untuk XAU & IDR, boleh sertakan konteks USD murni (1 artikel jika ada berita utama,
                        # atau 2 artikel sebagai proxy eksternal jika berita utama sedang kosong)
                        usd_support = [
                            r for r in scored
                            if focus_code not in r["currencies"]
                            and "USD" in r["currencies"]
                            and len(r["currencies"]) <= 2
                        ]
                        usd_support.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)

                        if primary_pool:
                            if focus_code in ("XAU", "IDR") and len(primary_pool) < top_k_news:
                                pool = primary_pool[: top_k_news - 1] + usd_support[:1]
                            else:
                                pool = primary_pool
                        elif focus_code in ("XAU", "IDR") and usd_support:
                            using_usd_proxy_only = True
                            pool = usd_support[:2]
                        else:
                            pool = []
                    else:
                        curr_only = [
                            r for r in scored
                            if any(c in r["currencies"] for c in explicit_currencies)
                        ]
                        curr_only.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                        direct_currency_match_count = len(curr_only)
                        pool = curr_only
                else:
                    matched_only = [r for r in scored if r["relevance_score"] > 0]
                    pool = matched_only if matched_only else scored
                    pool.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                    direct_currency_match_count = len(pool)

                matched_news = pool[:top_k_news]

        # 2. Retrieve kalender ekonomi (structured SQL + temporal awareness)
        if intent in ("calendar", "hybrid"):
            now_utc = datetime.now(timezone.utc)
            now_utc_str = now_utc.strftime("%Y-%m-%d %H:%M UTC")
            wants_past = bool(q_info.get("wants_past_events"))

            sql = """
                SELECT id, title, country, event_date, impact, forecast, previous, actual, notes
                FROM economic_events
                WHERE 1=1
            """
            params: list[Any] = []

            if wants_past:
                sql += " AND event_date < ?"
                params.append(now_utc_str)
            else:
                # Default: HANYA ambil agenda yang benar-benar belum lewat / akan datang!
                sql += " AND event_date >= ?"
                params.append(now_utc_str)

            if explicit_currencies:
                cal_codes = [c for c in explicit_currencies if c and c.upper() != "GLOBAL"]
                # Pergerakan Emas (XAU) & Rupiah (IDR) sangat dipengaruhi rilis data makro USD
                if any(c in cal_codes for c in ("XAU", "IDR")) and "USD" not in cal_codes:
                    cal_codes.append("USD")
                if cal_codes:
                    placeholders = ",".join("?" for _ in cal_codes)
                    sql += f" AND country IN ({placeholders})"
                    params.extend(cal_codes)

            if q_info["high_impact_only"]:
                sql += " AND LOWER(impact) = 'high'"

            if wants_past:
                sql += (
                    " ORDER BY event_date DESC, "
                    "CASE LOWER(impact) WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END LIMIT ?"
                )
                params.append(max(top_k_events, 40))
            else:
                # Ambil seluruh agenda mendatang minggu ini (biasanya <150 baris) agar indikator Medium/Low
                # seperti Pending Home Sales atau SECO Forecasts tidak terpotong sebelum pencocokan judul
                sql += (
                    " ORDER BY CASE LOWER(impact) WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, "
                    "event_date ASC"
                )

            cur.execute(sql, tuple(params))
            raw_cal = [
                _enrich_event_temporal_status(dict(r), now_utc) for r in cur.fetchall()
            ]

            # Jika user menanyakan event kalender spesifik (misal "Core Retail Sales", "Philly Fed", "SECO", atau "suku bunga BoE"),
            # cocokkan judul secara presisi dan saring agar agenda negara lain tidak ikut menempel
            if raw_cal and search_terms:
                def _ev_hits(ev: dict[str, Any]) -> int:
                    ev_t = ev["title"].lower()
                    hits = sum(1 for t in search_terms if len(t) >= 3 and t in ev_t)
                    if any(k in query.lower() for k in ("suku bunga", "bank rate", "policy rate", "refinancing")):
                        if any(k in ev_t for k in ("bank rate", "policy rate", "refinancing rate", "interest rate", "monetary policy")):
                            hits += 5
                    return hits

                scored_cal = []
                for ev in raw_cal:
                    h = _ev_hits(ev)
                    imp_rank = 1 if (ev.get("impact") or "").lower() == "high" else 2 if (ev.get("impact") or "").lower() == "medium" else 3
                    scored_cal.append((h, imp_rank, ev["event_date"], ev))

                scored_cal.sort(key=lambda x: (-x[0], x[1], x[2]))
                # Jika ada event yang cocok kuat dengan judul pertanyaan (hits >= 2), tampilkan hanya yang cocok (hits >= 1)
                if carried_context.get("type") == "event" and carried_context.get("event_title"):
                    target_title_low = carried_context["event_title"].lower()
                    exact_carried = [
                        ev for _, _, _, ev in scored_cal
                        if ev["title"].lower() == target_title_low
                        and (not carried_context.get("event_country") or ev["country"] == carried_context.get("event_country"))
                    ]
                    if exact_carried:
                        others = [ev for h, _, _, ev in scored_cal if ev not in exact_carried and h >= 1]
                        matched_events = (exact_carried + others)[:top_k_events]
                    else:
                        matched_events = [ev for _, _, _, ev in scored_cal[:top_k_events]]
                elif scored_cal and scored_cal[0][0] >= 2:
                    focused = [ev for h, _, _, ev in scored_cal if h >= 1]
                    matched_events = focused[:top_k_events]
                else:
                    matched_events = [ev for _, _, _, ev in scored_cal[:top_k_events]]
            else:
                matched_events = raw_cal[:top_k_events]

            # Fallback agenda global HANYA jika user tidak menyebut mata uang spesifik
            if not matched_events and not explicit_currencies and q_info["wants_calendar"] and not wants_past:
                cur.execute(
                    """
                    SELECT id, title, country, event_date, impact, forecast, previous, actual, notes
                    FROM economic_events
                    WHERE event_date >= ?
                    ORDER BY CASE LOWER(impact) WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, event_date ASC
                    LIMIT ?
                    """,
                    (now_utc_str, top_k_events),
                )
                matched_events = [
                    _enrich_event_temporal_status(dict(r), now_utc) for r in cur.fetchall()
                ]

    # Untuk event_analysis, jika user tidak menyebut mata uang eksplisit (misal cuma ketik "core retail sales"),
    # setelah event utama ditemukan, pastikan berita yang ditarik mencakup mata uang event tersebut (misal USD)
    if q_info["question_style"] == "event_analysis" and matched_events and not explicit_currencies:
        primary_ev_country = (matched_events[0].get("country") or "").upper()
        if primary_ev_country:
            with db_cursor() as cur:
                cur.execute(
                    """
                    SELECT id, title, summary, content, source, url,
                           published_at, currencies, sentiment_label, sentiment_score, keywords
                    FROM news_articles
                    ORDER BY published_at DESC
                    LIMIT 100
                    """
                )
                refetched = []
                for r in cur.fetchall():
                    row = dict(r)
                    row["currencies"] = parse_json_field(row["currencies"], [])
                    row["keywords"] = parse_json_field(row["keywords"], [])
                    if primary_ev_country in row["currencies"]:
                        row["relevance_score"] = _score_article_relevance(
                            row, search_terms=search_terms, explicit_currencies=[primary_ev_country]
                        )
                        refetched.append(row)
                if refetched:
                    refetched.sort(key=lambda x: (x["relevance_score"], x["published_at"]), reverse=True)
                    matched_news = refetched[:top_k_news]

    # Susun sitasi & ringkasan dokumen konteks terambil
    citations: list[dict[str, Any]] = []
    context_sections: list[str] = []

    if matched_news:
        news_lines = ["=== BERITA KEUANGAN & FOREX TERAMBIL ==="]
        for idx, art in enumerate(matched_news, start=1):
            citations.append(
                {
                    "type": "news",
                    "id": art["id"],
                    "title": art["title"],
                    "source": art["source"],
                    "date": art["published_at"],
                    "url": art["url"],
                    "metadata": {
                        "currencies": art["currencies"],
                        "sentiment_label": art["sentiment_label"],
                        "sentiment_score": art["sentiment_score"],
                        "relevance_score": art.get("relevance_score", 0.0),
                    },
                }
            )
            news_lines.append(
                f"[Berita #{idx} | Skor Relevansi: {art.get('relevance_score', 0)}] {art['title']}\n"
                f"Sumber: {art['source']} | Waktu: {art['published_at'][:16].replace('T', ' ')} UTC | "
                f"Aset: {', '.join(art['currencies'])} | Sentimen: {art['sentiment_label']} ({art['sentiment_score']:+.2f})\n"
                f"Isi: {art['content'] or art['summary']}"
            )
        context_sections.append("\n\n".join(news_lines))

    if matched_events:
        ev_lines = ["=== KALENDER EKONOMI TERAMBIL ==="]
        for idx, ev in enumerate(matched_events, start=1):
            citations.append(
                {
                    "type": "calendar",
                    "id": ev["id"],
                    "title": ev["title"],
                    "source": f"Economic Calendar ({ev['country']})",
                    "date": ev["event_date"],
                    "url": None,
                    "metadata": {
                        "country": ev["country"],
                        "impact": ev["impact"],
                        "forecast": ev["forecast"],
                        "previous": ev["previous"],
                        "actual": ev["actual"],
                        "status": ev.get("status", "upcoming"),
                        "relative_time": ev.get("relative_time", ""),
                    },
                }
            )
            ev_lines.append(
                f"[Event #{idx}] [{ev['country']} · {ev['impact']} Impact] {ev['title']} ({ev['event_date']})\n"
                f"Forecast: {ev['forecast'] or '-'} | Previous: {ev['previous'] or '-'} | Actual: {ev['actual'] or '-'}\n"
                f"Catatan: {ev['notes'] or '-'}"
            )
        context_sections.append("\n\n".join(ev_lines))

    context_text = (
        "\n\n".join(context_sections)
        if context_sections
        else "Belum ada data berita atau kalender ekonomi yang cocok di basis data lokal."
    )

    detected_fallback = [c for c in detect_currencies(query) if c != "GLOBAL"] if not explicit_currencies else explicit_currencies
    primary_event_title = (
        matched_events[0]["title"]
        if matched_events and q_info["question_style"] in ("event_analysis", "calendar_focus")
        else carried_context.get("event_title")
    )
    primary_event_country = (
        matched_events[0]["country"]
        if matched_events and q_info["question_style"] in ("event_analysis", "calendar_focus")
        else carried_context.get("event_country")
    )

    return {
        "intent": intent,
        "question_style": q_info["question_style"],
        "detected_currencies": explicit_currencies or detected_fallback,
        "explicit_currencies": explicit_currencies,
        "mentioned_pairs": q_info["mentioned_pairs"],
        "primary_event_title": primary_event_title,
        "primary_event_country": primary_event_country,
        "carried_context": carried_context,
        "search_terms": search_terms,
        "news_count": len(matched_news),
        "events_count": len(matched_events),
        "direct_currency_match_count": direct_currency_match_count,
        "using_usd_proxy_only": using_usd_proxy_only,
        "news_items": matched_news,
        "event_items": matched_events,
        "citations": citations,
        "context_text": context_text,
    }
