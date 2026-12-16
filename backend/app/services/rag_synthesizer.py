import re
from dataclasses import dataclass
from typing import Any

CURRENCY_NAMES: dict[str, str] = {
    "USD": "Dolar AS (USD)",
    "EUR": "Euro (EUR)",
    "GBP": "Poundsterling (GBP)",
    "JPY": "Yen Jepang (JPY)",
    "XAU": "Emas (XAU/USD)",
    "AUD": "Dolar Australia (AUD)",
    "CAD": "Dolar Kanada (CAD)",
    "CHF": "Franc Swiss (CHF)",
    "NZD": "Dolar Selandia Baru (NZD)",
    "IDR": "Rupiah Indonesia (IDR)",
}

CATALYST_EXPLANATIONS: dict[str, str] = {
    "hawkish": "sikap bank sentral yang cenderung ketat (*hawkish*), sehingga pasar menahan ekspektasi pemangkasan suku bunga",
    "dovish": "nada bank sentral yang lebih lunak (*dovish*), yang membuka peluang pelonggaran kebijakan moneter",
    "inflation": "tekanan inflasi yang masih menjadi sorotan utama pelaku pasar",
    "cpi": "rilis data inflasi konsumen (CPI) yang menjadi acuan penting arah suku bunga",
    "pce": "data inflasi PCE yang dipantau erat oleh bank sentral AS",
    "interest rate": "ekspektasi arah kebijakan suku bunga bank sentral",
    "rate cut": "spekulasi terkait waktu dan besaran pemangkasan suku bunga",
    "rate hike": "potensi kenaikan suku bunga untuk meredam inflasi",
    "nfp": "data ketenagakerjaan AS (Nonfarm Payrolls / NFP) yang kerap memicu volatilitas tinggi",
    "payroll": "ketahanan pasar tenaga kerja yang memengaruhi langkah bank sentral",
    "unemployment": "tingkat pengangguran sebagai indikator kesehatan ekonomi",
    "safe-haven": "arus minat pada aset lindung nilai (*safe-haven*) di tengah kehati-hatian pasar",
    "geopolitical": "faktor risiko geopolitik yang membuat investor mencari perlindungan aset",
    "yield": "pergerakan imbal hasil (*yield*) obligasi pemerintah yang turut menarik arus modal",
    "treasury": "dinamika imbal hasil US Treasury yang sering berbanding lurus dengan kekuatan USD",
    "slowdown": "tanda-tanda perlambatan aktivitas ekonomi yang menekan sentimen",
    "pmi": "data aktivitas sektor manufaktur dan jasa (PMI)",
    "gdp": "momentum pertumbuhan ekonomi (GDP)",
    "intervention": "kewaspadaan pasar terhadap potensi intervensi valas oleh otoritas moneter",
    "recession": "kekhawatiran perlambatan pertumbuhan atau risiko resesi",
    "fed": "arah komunikasi dan kebijakan Federal Reserve (The Fed)",
    "ecb": "sinyal kebijakan moneter dari European Central Bank (ECB)",
    "boj": "langkah normalisasi kebijakan dari Bank of Japan (BoJ)",
    "boe": "prospek suku bunga dari Bank of England (BoE)",
}


@dataclass
class PureRAGSynthesisResult:
    text: str
    engine: str
    pipeline_summary: str


def _join_id(items: list[str], conj: str = "serta") -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} {conj} {items[1]}"
    return "; ".join(items[:-1]) + f"; {conj} " + items[-1]


def _format_currency_label(code: str) -> str:
    return CURRENCY_NAMES.get(code.upper(), code.upper())


def _format_subject(retrieval: dict[str, Any]) -> str:
    pairs = retrieval.get("mentioned_pairs") or []
    explicit = retrieval.get("explicit_currencies") or []
    if pairs:
        if len(pairs) == 1:
            return pairs[0]
        return " dan ".join(pairs[:2])
    if explicit:
        if len(explicit) == 1:
            return _format_currency_label(explicit[0])
        if len(explicit) == 2:
            return f"{_format_currency_label(explicit[0])} dan {_format_currency_label(explicit[1])}"
        return ", ".join(_format_currency_label(c) for c in explicit[:3])
    return "pasar forex dan keuangan global"


def _describe_sentiment_soft(avg_score: float, bull: int, bear: int) -> str:
    if avg_score >= 0.25:
        return "cenderung **positif (Bullish)** dengan dorongan optimisme yang cukup terasa"
    if avg_score >= 0.10:
        return "sedikit **condong ke arah positif (Mildly Bullish)** meski pasar tetap mencermati data lanjutan"
    if avg_score <= -0.25:
        return "sedang **cukup tertekan (Bearish)** karena dominasi sentimen kehati-hatian"
    if avg_score <= -0.10:
        return "terlihat **agak melemah (Mildly Bearish)** seiring munculnya beberapa tekanan fundamental"
    if bull > 0 and bear > 0:
        return "masih **beragam / tarik-menarik (Mixed)** antara faktor pendorong dan tekanan risiko"
    return "relatif **netral dan stabil**, sembari menunggu katalis baru dari rilis data berikutnya"


def _sentiment_tag_id(label: str) -> str:
    if label == "bullish":
        return "bernuansa positif (Bullish)"
    if label == "bearish":
        return "bernuansa tertekan (Bearish)"
    return "bernuansa netral"


def _extract_best_excerpt(article: dict[str, Any], search_terms: list[str]) -> str:
    raw_text = (article.get("content") or article.get("summary") or "").strip()
    if not raw_text:
        return ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_text) if s.strip()]
    if not sentences:
        return raw_text[:280]

    # Pilih maksimal 2 kalimat paling relevan dengan kata kunci user
    scored_sents: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(sentences):
        low = sent.lower()
        hits = sum(1 for t in search_terms if t in low)
        scored_sents.append((hits, -idx, sent))

    scored_sents.sort(reverse=True)
    picked = [s for _, _, s in scored_sents[:2]]
    # Pertahankan urutan alami kalimat jika keduanya dari paragraf yang sama
    picked.sort(key=lambda s: sentences.index(s))
    return " ".join(picked)


def _collect_catalyst_narrative(news_items: list[dict[str, Any]], max_items: int = 3) -> list[str]:
    counts: dict[str, int] = {}
    for art in news_items:
        for kw in art.get("keywords", []):
            counts[kw] = counts.get(kw, 0) + 1
    ordered = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    explanations: list[str] = []
    for kw, _ in ordered:
        if kw in CATALYST_EXPLANATIONS and CATALYST_EXPLANATIONS[kw] not in explanations:
            explanations.append(CATALYST_EXPLANATIONS[kw])
        if len(explanations) >= max_items:
            break
    return explanations


def _format_date_friendly(iso_or_str: str) -> str:
    if not iso_or_str:
        return "terbaru"
    clean = iso_or_str.replace("T", " ").replace("+00:00", " UTC")
    return clean[:16]


def _build_out_of_domain_response() -> str:
    return "\n".join(
        [
            "Maaf, pertanyaan tersebut berada di luar cakupan layanan **FinNews**.",
            "",
            "Saya dirancang khusus untuk membantu menjawab pertanyaan seputar **berita keuangan, pasar forex, sentimen mata uang/komoditas (seperti USD, EUR, GBP, JPY, dan Emas/XAU), serta agenda kalender ekonomi**.",
            "",
            "Anda dapat mencoba menanyakan topik yang relevan, misalnya:",
            "- *\"Bagaimana sentimen Dolar AS (USD) dan arah suku bunga The Fed hari ini?\"*",
            "- *\"Kenapa harga emas (XAU/USD) bergerak hari ini?\"*",
            "- *\"Apa saja agenda kalender ekonomi High Impact minggu ini?\"*",
            "- *\"Bandingkan prospek EUR/USD dan GBP/USD berdasarkan berita terbaru.\"*",
        ]
    )


def _build_greeting_response() -> str:
    return "\n".join(
        [
            "Halo! Senang bisa membantu Anda memantau pasar keuangan hari ini.",
            "",
            "Saya adalah asisten **FinNews** yang langsung merangkum dan menelusuri basis data **berita forex** serta **kalender ekonomi** secara lokal. Anda bisa menanyakan hal-hal seperti:",
            "- **Kondisi & sentimen mata uang**, misalnya: *\"Bagaimana sentimen USD dan arah The Fed hari ini?\"*",
            "- **Penyebab pergerakan aset**, misalnya: *\"Kenapa emas (XAU/USD) atau EUR/USD bergerak hari ini?\"*",
            "- **Jadwal kalender ekonomi**, misalnya: *\"Ada rilis data High Impact apa saja minggu ini?\"*",
            "- **Perbandingan dua mata uang**, misalnya: *\"Bandingkan prospek EUR/USD dan GBP/USD berdasarkan berita terbaru.\"*",
            "",
            "Silakan tanyakan pasangan mata uang, berita, atau jadwal ekonomi yang sedang ingin Anda pantau.",
        ]
    )


def _build_calendar_section(events: list[dict[str, Any]], intro: str | None = None, detailed: bool = False) -> list[str]:
    if not events:
        return []

    lines: list[str] = []
    if intro:
        lines.append(intro)
    else:
        lines.append("**Agenda Kalender Ekonomi yang Perlu Dicermati**")

    for ev in events[:5]:
        impact = ev.get("impact", "Medium")
        impact_desc = (
            "berdampak tinggi (*High Impact*)"
            if impact.lower() == "high"
            else "berdampak menengah (*Medium Impact*)"
            if impact.lower() == "medium"
            else "berdampak ringan (*Low Impact*)"
        )
        fcst = (ev.get("forecast") or "").strip()
        prev = (ev.get("previous") or "").strip()
        actual = (ev.get("actual") or "").strip()

        has_fcst = bool(fcst and fcst != "-")
        has_prev = bool(prev and prev != "-")
        if has_fcst or has_prev:
            nums = f"perkiraan pasar (*forecast*) di **{fcst or '-'}** dibanding rilis sebelumnya **{prev or '-'}**"
            if actual:
                nums += f", dengan hasil aktual **{actual}**"
        else:
            nums = "berbentuk pidato/pernyataan kebijakan tanpa angka konsensus numerik"

        is_released = ev.get("status") == "released"
        rel_time = ev.get("relative_time") or ""
        rel_suffix = f" ({rel_time})" if rel_time else ""
        time_verb = "sudah dirilis pada" if is_released else "dijadwalkan pada"

        note = (ev.get("notes") or "").strip()
        # Abaikan catatan boilerplate redundan
        if note.lower().startswith("kalender ekonomi "):
            note = ""

        if detailed and note:
            lines.append(
                f"- **{ev['title']} ({ev['country']})** — {time_verb} `{ev['event_date']}`{rel_suffix} dan tergolong {impact_desc}. "
                f"Catatan angka: {nums}. {note}"
            )
        else:
            lines.append(
                f"- **{ev['title']} ({ev['country']})** — {time_verb} `{ev['event_date']}`{rel_suffix} ({impact_desc}), {nums}."
            )

    return lines


def _build_news_story_paragraphs(
    news_items: list[dict[str, Any]],
    search_terms: list[str],
    limit: int = 3,
) -> list[str]:
    lines: list[str] = []
    for idx, art in enumerate(news_items[:limit], start=1):
        excerpt = _extract_best_excerpt(art, search_terms)
        sent_desc = _sentiment_tag_id(art.get("sentiment_label", "neutral"))
        date_str = _format_date_friendly(art.get("published_at", ""))
        assets = ", ".join(art.get("currencies") or ["GLOBAL"])
        lines.append(
            f"{idx}. **{art['title']}** *({art['source']} · {date_str})*\n"
            f"   Berita ini berkaitan dengan `{assets}` dan {sent_desc}. "
            f"Inti laporannya menyebutkan: \"{excerpt}\""
        )
    return lines


def _build_comparison_response(retrieval: dict[str, Any]) -> str:
    currencies = retrieval.get("explicit_currencies") or ["EUR", "GBP"]
    compare_targets = [c for c in currencies if c != "USD"]
    if len(compare_targets) < 2:
        compare_targets = currencies[:2]
    else:
        compare_targets = compare_targets[:2]

    news_items = retrieval.get("news_items") or []
    events = retrieval.get("event_items") or []
    search_terms = retrieval.get("search_terms") or []

    c1, c2 = compare_targets[0], compare_targets[1]
    c1_news = [n for n in news_items if c1 in n.get("currencies", [])]
    c2_news = [n for n in news_items if c2 in n.get("currencies", [])]

    def _summarize_one(code: str, items: list[dict[str, Any]]) -> tuple[float, list[str]]:
        if not items:
            return 0.0, [
                f"**{_format_currency_label(code)}:** Belum ada sorotan berita khusus yang dominan di database saat ini, sehingga sentimennya terlihat masih relatif netral."
            ]
        avg = sum(float(i.get("sentiment_score") or 0.0) for i in items) / len(items)
        bull = sum(1 for i in items if i.get("sentiment_label") == "bullish")
        bear = sum(1 for i in items if i.get("sentiment_label") == "bearish")
        mood = _describe_sentiment_soft(avg, bull, bear)
        catalysts = _collect_catalyst_narrative(items, max_items=2)
        top = items[0]
        excerpt = _extract_best_excerpt(top, search_terms)

        block = [
            f"**{_format_currency_label(code)}** saat ini {mood} (rata-rata skor sentimen `{avg:+.2f}` dari {len(items)} berita relevan)."
        ]
        if catalysts:
            block.append(f"Pergerakan sentimennya banyak dipengaruhi oleh {_join_id(catalysts)}.")
        block.append(
            f"Sorotan terbarunya datang dari *{top['source']}* berjudul **\"{top['title']}\"**, yang menggarisbawahi bahwa: \"{excerpt}\""
        )
        return avg, block

    s1, b1 = _summarize_one(c1, c1_news)
    s2, b2 = _summarize_one(c2, c2_news)

    lines: list[str] = [
        f"Menarik sekali membandingkan dinamika **{_format_currency_label(c1)}** dan **{_format_currency_label(c2)}** berdasarkan berita keuangan yang tersedia saat ini. Keduanya memiliki konteks fundamental yang cukup kontras untuk diperhatikan:",
        "",
        *b1,
        "",
        *b2,
        "",
    ]

    # Kesimpulan perbandingan yang lembut & kontekstual
    diff = s1 - s2
    if abs(diff) >= 0.15:
        stronger = _format_currency_label(c1 if diff > 0 else c2)
        weaker = _format_currency_label(c2 if diff > 0 else c1)
        lines.append(
            f"**Gambaran Perbandingan Singkat:** Secara arus berita saat ini, **{stronger}** memiliki dukungan sentimen fundamental yang sedikit lebih konstruktif dibandingkan **{weaker}**. "
            "Meski begitu, arah pasar tetap sangat peka terhadap kejutan rilis data ekonomi dan komentar bank sentral masing-masing."
        )
    else:
        lines.append(
            f"**Gambaran Perbandingan Singkat:** Sentimen antara **{_format_currency_label(c1)}** dan **{_format_currency_label(c2)}** tergolong cukup berimbang saat ini, sehingga rilis data ekonomi terdekat kemungkinan akan menjadi penentu arah selanjutnya."
        )

    if events:
        lines.append("")
        lines.extend(
            _build_calendar_section(
                events[:3],
                intro=f"**Jadwal Ekonomi Terdekat untuk {c1} & {c2}:**",
                detailed=False,
            )
        )
        top_ev = events[0]
        rel = f" ({top_ev['relative_time']})" if top_ev.get("relative_time") else ""
        lines.extend(
            [
                "",
                f"**Fokus Penentu Perbandingan:** Rilis **{top_ev['title']} ({top_ev['country']})**{rel} berpotensi menjadi pengubah keseimbangan sentimen antara **{_format_currency_label(c1)}** dan **{_format_currency_label(c2)}** dalam jangka pendek.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                f"**Fokus Penentu Perbandingan:** Tanpa agenda besar terdekat di kalender untuk **{c1}** dan **{c2}**, arah relatif keduanya kemungkinan besar masih mengikuti perkembangan berita bank sentral dan sentimen risiko global.",
            ]
        )
    return "\n".join(lines)


def _describe_event_significance(ev: dict[str, Any]) -> str:
    t = (ev.get("title") or "").lower()
    if any(k in t for k in ("bank rate", "policy rate", "refinancing rate", "monetary policy", "interest rate")):
        return "Keputusan suku bunga dan pernyataan kebijakan bank sentral biasanya memicu repricing cepat pada pasangan mata uang terkait."
    if any(k in t for k in ("cpi", "ppi", "pce", "inflation")):
        return "Angka inflasi di atas ekspektasi umumnya memperkuat ekspektasi suku bunga ketat (*hawkish*) dan menopang mata uangnya, sedangkan angka lebih lunak cenderung menekan."
    if any(k in t for k in ("retail sales", "gdp", "pmi")):
        return "Data aktivitas konsumsi/ekonomi yang melampaui *forecast* biasanya mendukung penguatan mata uang, sementara realisasi di bawah konsensus dapat menambah tekanan jual."
    if any(k in t for k in ("employment", "unemployment", "payroll", "nfp", "jobs")):
        return "Pasar tenaga kerja yang solid cenderung menjaga sikap bank sentral tetap ketat, sedangkan pelemahan tenaga kerja membuka ruang pelonggaran suku bunga."
    return "Selisih antara angka aktual (*Actual*) dan perkiraan (*Forecast*) akan menjadi pemicu utama arah volatilitas saat rilis."


def _parse_numeric_metric(raw: str) -> float | None:
    if not raw:
        return None
    s = raw.strip().replace(",", "")
    m = re.match(r"^(-?\d+(?:\.\d+)?)\s*([%KMBT]?)$", s, re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).upper()
    if unit == "K":
        val *= 1_000
    elif unit == "M":
        val *= 1_000_000
    elif unit == "B":
        val *= 1_000_000_000
    return val


def _is_inverse_indicator(title: str) -> bool:
    t = title.lower()
    return any(k in t for k in ("unemployment", "jobless", "claims", "deficit"))


def _explain_indicator_meaning(title: str, country: str) -> str:
    t = title.lower()
    curr_name = _format_currency_label(country)
    if "core retail" in t:
        return (
            f"**{title}** mengukur perubahan nilai penjualan ritel di luar sektor otomotif yang cenderung fluktuatif. "
            f"Indikator ini menjadi tolok ukur utama kekuatan konsumsi rumah tangga dan sangat diperhatikan bank sentral dalam menilai daya tahan ekonomi {curr_name}."
        )
    if "retail sales" in t:
        return (
            f"**{title}** mencerminkan total belanja konsumen ritel sebagai motor utama pertumbuhan ekonomi yang memengaruhi ekspektasi suku bunga {curr_name}."
        )
    if any(k in t for k in ("bank rate", "policy rate", "refinancing rate", "interest rate", "monetary policy")):
        return (
            f"**{title}** merupakan keputusan utama suku bunga acuan bank sentral yang secara langsung menentukan daya tarik imbal hasil {curr_name}."
        )
    if any(k in t for k in ("cpi", "ppi", "pce", "inflation")):
        return (
            f"**{title}** mengukur laju tekanan inflasi yang menjadi pertimbangan paling krusial bagi bank sentral dalam menentukan arah suku bunga {curr_name}."
        )
    if any(k in t for k in ("nfp", "payroll", "employment", "unemployment", "jobless")):
        return (
            f"**{title}** menggambarkan tingkat ketatnya pasar tenaga kerja, yang secara langsung memengaruhi ekspektasi pertumbuhan upah, inflasi, dan suku bunga {curr_name}."
        )
    if "gdp" in t:
        return (
            f"**{title}** mengukur laju pertumbuhan ekonomi secara keseluruhan dan menjadi indikator utama kesehatan makroekonomi {curr_name}."
        )
    if any(k in t for k in ("pmi", "philly", "manufacturing", "services")):
        return (
            f"**{title}** merupakan indikator awal (*leading indicator*) aktivitas bisnis dan sektor industri yang sering memberi sinyal awal perlambatan atau ekspansi ekonomi {curr_name}."
        )
    return (
        f"**{title}** merupakan rilis indikator makroekonomi penting yang menjadi acuan pelaku pasar dalam menilai prospek kebijakan moneter {curr_name}."
    )


def _build_event_analysis_response(user_query: str, retrieval: dict[str, Any]) -> str:
    """Analisis mendalam indikator kalender ekonomi: arti indikator, perbandingan Forecast vs Previous (Good/Bad),
    skenario bullish/bearish saat rilis, dan konteks berita live terbaru."""
    events = retrieval.get("event_items") or []
    news_items = retrieval.get("news_items") or []
    search_terms = retrieval.get("search_terms") or []

    if not events:
        return _build_contextual_rag_response(user_query, retrieval)

    # Jika beberapa event cocok dan event teratas tidak punya angka forecast numerik (misal "MPC Votes" 5-0-4),
    # utamakan event saudara di negara & jam yang sama yang memiliki angka numerik jelas (misal "Official Bank Rate" 4.25%)
    primary = events[0]
    if _parse_numeric_metric(primary.get("forecast") or "") is None:
        for alt in events[1:3]:
            if (
                alt.get("country") == primary.get("country")
                and alt.get("event_date") == primary.get("event_date")
                and _parse_numeric_metric(alt.get("forecast") or "") is not None
            ):
                primary = alt
                break
    country = (primary.get("country") or "USD").upper()
    curr_label = _format_currency_label(country)
    title = primary["title"]
    ev_date = primary.get("event_date", "-")
    rel = f" ({primary['relative_time']})" if primary.get("relative_time") else ""
    fcst_str = (primary.get("forecast") or "").strip()
    prev_str = (primary.get("previous") or "").strip()

    fcst_num = _parse_numeric_metric(fcst_str)
    prev_num = _parse_numeric_metric(prev_str)
    inverse = _is_inverse_indicator(title)

    carried = retrieval.get("carried_context") or {}
    is_event_followup = carried.get("type") == "event"
    impact_targets = carried.get("impact_target_currencies") or []
    cross_targets = [c for c in impact_targets if c != country]

    # 1. Pembuka: jika lanjutan dari turn sebelumnya, langsung sambung konteks (tidak mengulang definisi!)
    lines: list[str] = []
    if is_event_followup and cross_targets:
        target_label = " dan ".join(_format_currency_label(c) for c in cross_targets[:2])
        lines.append(
            f"Melanjutkan pembahasan **{title} ({country})** sebelumnya (jadwal `{ev_date}`{rel}, forecast `{fcst_str or '-'}` vs sebelumnya `{prev_str or '-'}`), "
            f"berikut analisis dampaknya terhadap **{target_label}**:"
        )
        lines.append("")
        if country == "USD":
            lines.append(
                f"**Jalur Transmisi ke {target_label}:** Karena **{title}** merupakan rilis data Amerika Serikat, "
                f"dampaknya ke **{target_label}** umumnya bekerja secara **berkebalikan (invers)** melalui pergerakan Dolar AS (USD) dan imbal hasil obligasi AS."
            )
            if fcst_num is not None and prev_num is not None:
                is_usd_weak_cons = (fcst_num > prev_num) if inverse else (fcst_num < prev_num)
                lines.append("")
                if is_usd_weak_cons:
                    lines.append(
                        f"- **Konsensus Saat Ini (`{fcst_str}` vs `{prev_str}`):** Ekspektasi perlambatan data AS ini cenderung **membatasi penguatan USD**, sehingga secara teori **cukup suportif (positif) bagi {target_label}**."
                    )
                else:
                    lines.append(
                        f"- **Konsensus Saat Ini (`{fcst_str}` vs `{prev_str}`):** Ekspektasi data AS yang menguat berpotensi **menopang USD**, sehingga cenderung **memberi tekanan pada {target_label}**."
                    )
                lines.append(
                    f"- **Jika Aktual Lebih Lemah dari `{fcst_str}`:** USD berpotensi tertekan → membuka peluang **penguatan / rebound bagi {target_label}**."
                )
                lines.append(
                    f"- **Jika Aktual Lebih Kuat dari `{fcst_str}`:** USD berpotensi kembali menguat → berisiko **menekan {target_label}** dalam jangka pendek."
                )
        else:
            lines.append(
                f"Pergerakan **{target_label}** terhadap **{country}** akan mengikuti selisih angka aktual **{title}** dibandingkan konsensus `{fcst_str or '-'}`."
            )

        # Tambahkan berita live dari target aset jika ada
        if news_items:
            lines.append("")
            lines.append(f"**Konteks Berita Terbaru Terkait {target_label} & {country}:**")
            lines.extend(_build_news_story_paragraphs(news_items, search_terms, limit=2))

        lines.append("")
        lines.append(
            f"**Ringkasan Dampak ke {target_label}:** Pantau reaksi awal USD sesaat setelah **{title}** rilis pada `{ev_date}` — kejutan data yang menyimpang jauh dari `{fcst_str or 'konsensus'}` akan menjadi pemicu arah utama bagi **{target_label}**."
        )
        return "\n".join(lines)

    if is_event_followup:
        lines.extend(
            [
                f"Melanjutkan pembahasan **{title} ({country})** sebelumnya (dijadwalkan `{ev_date}`{rel}), berikut penjabaran langsung dampaknya terhadap **{curr_label}**:",
                "",
            ]
        )
    else:
        lines.extend(
            [
                _explain_indicator_meaning(title, country),
                "",
            ]
        )

    # 2. Analisis Kuantitatif Forecast vs Previous (Apakah Good or Bad untuk mata uang?)
    if fcst_num is not None and prev_num is not None:
        diff = fcst_num - prev_num
        is_positive_surprise_direction = (diff < 0) if inverse else (diff > 0)
        is_negative_direction = (diff > 0) if inverse else (diff < 0)

        if abs(diff) < 1e-9:
            verdict_label = f"**Netral / Stabil untuk {country}**"
            verdict_reason = (
                f"karena perkiraan pasar (`{fcst_str}`) sama persis dengan rilis sebelumnya (`{prev_str}`), "
                f"menandakan pasar belum mengantisipasi perubahan tren besar sebelum angka aktual keluar."
            )
        elif is_positive_surprise_direction:
            verdict_label = f"**Cenderung Positif (Good / Bullish for {country})**"
            direction_word = "menurun (membaik)" if inverse else "meningkat"
            verdict_reason = (
                f"karena konsensus pasar memperkirakan angka {direction_word} dari `{prev_str}` menjadi `{fcst_str}`, "
                f"yang memberi sinyal fundamental lebih solid dan berpotensi menjaga sikap ketat bank sentral."
            )
        else:
            verdict_label = f"**Cenderung Kurang Baik (Bad / Bearish for {country})**"
            direction_word = "naik (memburuk)" if inverse else "melambat / turun"
            extra_contraction = " hingga masuk ke zona kontraksi negatif" if (not inverse and fcst_num < 0 <= prev_num) else ""
            verdict_reason = (
                f"karena konsensus pasar memperkirakan angka {direction_word} dari `{prev_str}` ke `{fcst_str}`{extra_contraction}. "
                f"Ekspektasi pelemahan ini biasanya mengurangi dukungan bagi sikap terlalu ketat (*hawkish*) dari bank sentral."
            )

        lines.append(
            f"**Penilaian Konsensus Awal** ({title} · `{ev_date}`{rel}):\n"
            f"Secara angka perkiraan sebelum rilis, ekspektasi pasar saat ini {verdict_label} {verdict_reason}"
        )

        # Cek jika ada rilis pendamping pada jam & negara yang sama (misal Core Retail Sales + Headline Retail Sales)
        companions = [
            e for e in events
            if e.get("id") != primary.get("id")
            and e.get("country") == country
            and e.get("event_date") == ev_date
        ][:2]
        if companions:
            comp_parts = []
            for c_ev in companions:
                cf = c_ev.get("forecast") or "-"
                cp = c_ev.get("previous") or "-"
                comp_parts.append(f"**{c_ev['title']}** (forecast `{cf}` vs sebelumnya `{cp}`)")
            lines.append(
                f"Di waktu yang sama juga dirilis {', '.join(comp_parts)}, sehingga pasar akan membaca keduanya secara bersamaan."
            )

        # 3. Skenario Konkret Good vs Bad Saat Rilis Aktual
        lines.append("")
        lines.append(f"**Skenario Dampak Saat Rilis untuk {curr_label}:**")
        if inverse:
            lines.append(
                f"- **Good for {country} (Bullish):** Jika angka aktual keluar **lebih rendah dari `{fcst_str}`** "
                f"→ menandakan kondisi lebih kuat dari kekhawatiran pasar, berpotensi mendorong penguatan **{country}**."
            )
            lines.append(
                f"- **Bad for {country} (Bearish):** Jika angka aktual keluar **lebih tinggi dari `{fcst_str}`** "
                f"→ mengonfirmasi pelemahan yang bisa memicu tekanan jual pada **{country}**."
            )
        else:
            lines.append(
                f"- **Good for {country} (Bullish):** Jika angka aktual keluar **di atas `{fcst_str}`** "
                f"(terutama jika jauh melampaui konsensus) → mengindikasikan ekonomi lebih tangguh dari perkiraan pasar, "
                f"mendukung imbal hasil obligasi serta berpotensi **menguatkan {country}**."
            )
            usd_ripple = (
                " (sekaligus membuka ruang rebound bagi Emas/XAU, EUR/USD, dan Rupiah)"
                if country == "USD"
                else ""
            )
            lines.append(
                f"- **Bad for {country} (Bearish):** Jika angka aktual keluar **sesuai `{fcst_str}` atau lebih rendah lagi** "
                f"→ mengonfirmasi perlambatan sesuai kekhawatiran pasar dan berpotensi **menekan {country}**{usd_ripple}."
            )
    else:
        lines.append(
            f"**Jadwal & Fokus Rilis:** **{title} ({country})** dijadwalkan pada `{ev_date}`{rel}. "
            f"Karena agenda ini tidak memiliki perbandingan angka *forecast* vs *previous* numerik, pelaku pasar akan menilai nada pernyataan resminya — "
            f"nada ketat (*hawkish*) cenderung **Good for {country}**, sedangkan nada lunak (*dovish*) cenderung **Bad for {country}**."
        )

    # 4. Konteks Berita Keuangan Live Terkait (menghubungkan data kalender dengan kondisi pasar aktual!)
    if news_items:
        scores = [float(a.get("sentiment_score") or 0.0) for a in news_items]
        avg_score = sum(scores) / len(scores)
        bull_cnt = sum(1 for a in news_items if a.get("sentiment_label") == "bullish")
        bear_cnt = sum(1 for a in news_items if a.get("sentiment_label") == "bearish")
        mood = _describe_sentiment_soft(avg_score, bull_cnt, bear_cnt)

        lines.append("")
        lines.append(f"**Konteks Berita Live Terkait {curr_label} Menjelang Rilis:**")
        lines.append(
            f"Dari {len(news_items)} berita terbaru yang berkaitan dengan **{country}**, sentimen pasar menjelang rilis saat ini {mood} (skor `{avg_score:+.2f}`)."
        )
        lines.extend(_build_news_story_paragraphs(news_items, search_terms, limit=2))

        # Kesimpulan tajam yang menggabungkan positioning berita live + angka konsensus!
        lines.append("")
        if fcst_num is not None and prev_num is not None:
            is_cons_weak = (fcst_num > prev_num) if inverse else (fcst_num < prev_num)
            is_cons_strong = (fcst_num < prev_num) if inverse else (fcst_num > prev_num)
            if avg_score >= 0.05 and is_cons_weak:
                lines.append(
                    f"**Kesimpulan Taktis:** Di tengah sentimen berita **{country}** yang cenderung positif (skor `{avg_score:+.2f}`), "
                    f"konsensus **{title}** justru diperkirakan melemah (`{fcst_str}` vs `{prev_str}`). "
                    f"Kondisi kontras ini membuat risiko koreksi/*profit-taking* cukup tinggi jika rilis aktual benar-benar lemah; "
                    f"sebaliknya, kejutan di atas `{fcst_str}` dapat memperpanjang momentum penguatan **{country}**."
                )
            elif avg_score <= -0.05 and is_cons_strong:
                lines.append(
                    f"**Kesimpulan Taktis:** Meskipun berita **{country}** belakangan masih bernada tertekan (skor `{avg_score:+.2f}`), "
                    f"konsensus **{title}** justru membaik (`{fcst_str}` vs `{prev_str}`). "
                    f"Jika rilis aktual memenuhi atau melampaui `{fcst_str}`, hal ini berpotensi menjadi pemicu *rebound* jangka pendek bagi **{country}**."
                )
            elif is_cons_weak:
                lines.append(
                    f"**Kesimpulan Taktis:** Baik sentimen berita maupun konsensus **{title}** (`{fcst_str}` vs `{prev_str}`) sama-sama mengarah pada kehati-hatian terhadap **{country}**. "
                    f"Rilis aktual di bawah `{fcst_str}` berisiko memperdalam pelemahan, sementara hanya kejutan positif yang kuat yang mampu membalikkan sentimen."
                )
            else:
                lines.append(
                    f"**Kesimpulan Taktis:** Dengan konsensus **{title}** di `{fcst_str}` (vs `{prev_str}`) dan berita live **{country}** yang masih dinamis, "
                    f"perhatikan reaksi volatilitas awal pada `{ev_date}` terutama jika terjadi deviasi besar dari angka konsensus."
                )
        else:
            lines.append(
                f"**Kesimpulan Taktis:** Fokus utama untuk **{country}** tertuju pada nada pernyataan resmi **{title}** pada `{ev_date}` serta respons pasar terhadap selisih ekspektasi kebijakan bank sentral."
            )
    else:
        lines.append("")
        lines.append(
            f"**Kesimpulan Taktis:** Fokus utama pasar untuk **{country}** tertuju pada selisih antara angka aktual **{title}** dan konsensus `{fcst_str or '-'}` saat rilis `{ev_date}`."
        )

    return "\n".join(lines)


def _build_calendar_only_response(user_query: str, retrieval: dict[str, Any]) -> str:
    events = retrieval.get("event_items") or []
    subject = _format_subject(retrieval)
    q_low = user_query.lower()

    if not events:
        return (
            f"Untuk saat ini, belum ada jadwal kalender ekonomi mendatang yang tercatat khusus untuk **{subject}** di database live. "
            "Anda dapat menekan **Perbarui Data Live** atau menanyakan agenda mata uang utama lainnya seperti **USD**, **EUR**, **GBP**, **JPY**, atau **AUD**."
        )

    high_events = [e for e in events if (e.get("impact") or "").lower() == "high"]
    other_events = [e for e in events if (e.get("impact") or "").lower() != "high"]
    all_released = all(e.get("status") == "released" for e in events)
    is_direct_lookup = any(
        k in q_low
        for k in (
            "kapan", "jam berapa", "berapa forecast", "berapa perkiraan",
            "keputusan suku bunga", "perkiraan", "prediksi", "konsensus", "bentar lagi rilis",
        )
    )

    lines: list[str] = []

    # Jawab langsung to-the-point jika user menanyakan waktu/angka event spesifik!
    if is_direct_lookup and not all_released:
        top = events[0]
        rel = f" ({top['relative_time']})" if top.get("relative_time") else ""
        fcst = (top.get("forecast") or "").strip()
        prev = (top.get("previous") or "").strip()
        if fcst and fcst != "-":
            num_part = f"dengan perkiraan pasar (*forecast*) di **{fcst}** (sebelumnya **{prev or '-'}**)"
        else:
            num_part = "berbentuk pernyataan/keputusan kebijakan tanpa angka konsensus tunggal"

        lines.append(
            f"Untuk **{top['title']} ({top['country']})**, jadwal rilisnya adalah `{top['event_date']}`{rel}, {num_part}."
        )
        lines.append("")
    elif all_released:
        lines.append(
            f"Berikut rangkuman rilis data ekonomi **{subject}** yang **sudah lewat / telah dirilis** baru-baru ini "
            f"(total **{len(events)} rilis**, termasuk **{len(high_events)} data berdampak tinggi**):"
        )
        lines.append("")
    else:
        lines.append(
            f"Berikut rangkuman agenda kalender ekonomi **mendatang** terkait **{subject}** yang masih akan dirilis. "
            f"Tercatat **{len(events)} jadwal relevan**, termasuk **{len(high_events)} rilis berdampak tinggi** (*High Impact*):"
        )
        lines.append("")

    if high_events:
        lines.extend(
            _build_calendar_section(
                high_events,
                intro=(
                    "**Rilis Berdampak Tinggi (Sudah Lewat):**"
                    if all_released
                    else "**Agenda Berdampak Tinggi (High Impact):**"
                ),
                detailed=True,
            )
        )

    if other_events:
        lines.append("")
        lines.extend(
            _build_calendar_section(
                other_events,
                intro=(
                    "**Rilis Pendukung (Medium / Low Impact):**"
                    if all_released
                    else "**Agenda Pendukung Lainnya (Medium / Low Impact):**"
                ),
                detailed=True,
            )
        )

    primary_ev = high_events[0] if high_events else events[0]
    lines.extend(
        [
            "",
            f"**Dampak yang Perlu Dicermati ({primary_ev['country']}):** {_describe_event_significance(primary_ev)}",
        ]
    )
    return "\n".join(lines)


def _build_dynamic_conclusion(
    style: str,
    subject: str,
    explicit_currencies: list[str],
    avg_score: float,
    bull_cnt: int,
    bear_cnt: int,
    neut_cnt: int,
    catalysts: list[str],
    upcoming_events: list[dict[str, Any]],
    using_usd_proxy_only: bool,
) -> str:
    """Menyusun kesimpulan yang unik, kontekstual, dan tidak berulang di setiap pertanyaan."""
    primary_catalyst = catalysts[0] if catalysts else "perkembangan data makroekonomi dan komunikasi bank sentral"
    top_ev = upcoming_events[0] if upcoming_events else None

    if top_ev:
        ev_label = f"**{top_ev['title']} ({top_ev['country']})**"
        rel = f" ({top_ev['relative_time']})" if top_ev.get("relative_time") else ""
        fcst = (top_ev.get("forecast") or "").strip()
        ev_detail = f"{ev_label}{rel}" + (f" dengan konsensus `{fcst}`" if fcst and fcst != "-" else "")
    else:
        ev_detail = ""

    # 1. Kasus khusus: proxy USD karena berita khusus mata uang belum tersedia
    if using_usd_proxy_only:
        if ev_detail:
            return (
                f"**Catatan Konteks {subject}:** Karena belum ada berita domestik khusus yang masuk untuk **{subject}**, "
                f"penggerak eksternal utamanya saat ini datang dari dinamika **Dolar AS (USD)** — terutama {primary_catalyst}. "
                f"Perhatikan rilis {ev_detail}; penguatan USD pasca-rilis biasanya cenderung memberi tekanan tambahan pada **{subject}**."
            )
        return (
            f"**Catatan Konteks {subject}:** Belum ada berita khusus terbaru untuk **{subject}** di arsip saat ini, "
            f"sehingga arah pergerakannya lebih banyak mencerminkan kekuatan **Dolar AS (USD)** dan sentimen risiko global."
        )

    # 2. Gaya pertanyaan penyebab ("kenapa melemah/naik/bergerak")
    if style == "cause_analysis":
        if avg_score <= -0.14:
            tone_line = f"Tekanan pada **{subject}** sejauh ini berakar pada {primary_catalyst} yang membuat minat beli masih tertahan ({bear_cnt} berita tertekan berbanding {bull_cnt} positif)."
        elif avg_score >= 0.14:
            tone_line = f"Penguatan sentimen **{subject}** terutama ditopang oleh {primary_catalyst}, dengan dominasi pemberitaan konstruktif ({bull_cnt} positif berbanding {bear_cnt} tertekan)."
        else:
            tone_line = f"Pergerakan **{subject}** masih dibayangi tarik-menarik sentimen ({bull_cnt} positif, {neut_cnt} netral, {bear_cnt} tertekan), dengan fokus utama pada {primary_catalyst}."

        if ev_detail:
            if any(c in explicit_currencies for c in ("XAU", "IDR")) and top_ev["country"] == "USD":
                target_non_usd = "Emas (XAU/USD)" if "XAU" in explicit_currencies else "Rupiah Indonesia (IDR)"
                return (
                    f"**Intisari Penyebab ({subject}):** {tone_line} "
                    f"Untuk sesi berikutnya, rilis {ev_detail} menjadi katalis penentu — angka AS yang lebih kuat dari perkiraan cenderung mendorong USD dan menekan **{target_non_usd}**, "
                    f"sedangkan hasil lebih lemah dapat membuka ruang pemulihan."
                )
            return (
                f"**Intisari Penyebab ({subject}):** {tone_line} "
                f"Fokus terdekat kini mengarah pada {ev_detail}. {_describe_event_significance(top_ev)}"
            )
        return f"**Intisari Penyebab ({subject}):** {tone_line}"

    # 3. Gaya pertanyaan arah / prospek / sentimen ("kemana arah", "bagaimana prospek")
    if style == "sentiment_outlook":
        if avg_score >= 0.14:
            bias_desc = f"Bias berita jangka pendek untuk **{subject}** sedang **condong positif (skor `{avg_score:+.2f}`)**, ditopang {primary_catalyst}."
            watch = (
                f"Konfirmasi kelanjutan momentumnya akan bergantung pada hasil {ev_detail}."
                if ev_detail
                else "Selama sentimen positif ini bertahan tanpa kejutan negatif baru, minat beli relatif terjaga."
            )
        elif avg_score <= -0.14:
            bias_desc = f"Bias berita jangka pendek untuk **{subject}** masih **cenderung tertekan (skor `{avg_score:+.2f}`)** akibat {primary_catalyst}."
            watch = (
                f"Pelaku pasar menanti {ev_detail} untuk melihat apakah tekanan jual mulai mereda atau justru berlanjut."
                if ev_detail
                else "Pemulihan signifikan kemungkinan masih menunggu katalis fundamental baru yang lebih suportif."
            )
        else:
            bias_desc = (
                f"Arah jangka pendek **{subject}** belum menunjukkan dominasi tunggal "
                f"(skor `{avg_score:+.2f}`: {bull_cnt} positif, {neut_cnt} netral, {bear_cnt} tertekan), sehingga pergerakan berpotensi fluktuatif dalam rentang terbatas."
            )
            watch = (
                f"Katalis penentu arah berikutnya kemungkinan datang dari {ev_detail}."
                if ev_detail
                else "Pasar masih menunggu pemicu makro baru untuk keluar dari fase konsolidasi."
            )
        return f"**Prospek Singkat {subject}:** {bias_desc} {watch}"

    # 4. Gaya pertanyaan ringkasan berita
    if style == "news_summary":
        if ev_detail:
            return (
                f"**Sorotan Utama:** Rangkuman pemberitaan **{subject}** kali ini didominasi isu {primary_catalyst}, "
                f"dengan agenda volatilitas terdekat tertuju pada {ev_detail}."
            )
        return (
            f"**Sorotan Utama:** Arus berita **{subject}** saat ini berpusat pada {primary_catalyst} "
            f"dengan nada sentimen agregat di `{avg_score:+.2f}`."
        )

    # 5. General Q&A yang spesifik konteks
    if ev_detail:
        return (
            f"**Poin Penting {subject}:** Berdasarkan sumber terbaru (skor sentimen `{avg_score:+.2f}`), "
            f"isu kunci yang menggerakkan **{subject}** adalah {primary_catalyst}, dengan katalis terdekat pada {ev_detail}."
        )
    return (
        f"**Poin Penting {subject}:** Sentimen berita terkait **{subject}** saat ini berada di skor `{avg_score:+.2f}` "
        f"dengan fokus utama pasar pada {primary_catalyst}."
    )


def _build_contextual_rag_response(user_query: str, retrieval: dict[str, Any]) -> str:
    style = retrieval.get("question_style", "general_qa")
    news_items = retrieval.get("news_items") or []
    events = retrieval.get("event_items") or []
    search_terms = retrieval.get("search_terms") or []
    explicit_currencies = retrieval.get("explicit_currencies") or []
    using_usd_proxy_only = bool(retrieval.get("using_usd_proxy_only"))
    subject = _format_subject(retrieval)

    if not news_items and not events:
        return (
            f"Saya sudah menelusuri arsip berita keuangan dan kalender ekonomi live untuk **{subject}**, "
            "namun saat ini belum ditemukan berita atau agenda khusus yang membahas mata uang tersebut. "
            "Anda dapat menekan tombol **Perbarui Data Live** untuk menarik rilis terbaru, atau menanyakan mata uang utama seperti **USD**, **EUR**, **GBP**, **JPY**, **XAU/USD**, maupun **IDR**."
        )

    scores = [float(a.get("sentiment_score") or 0.0) for a in news_items]
    avg_score = (sum(scores) / len(scores)) if scores else 0.0
    bull_cnt = sum(1 for a in news_items if a.get("sentiment_label") == "bullish")
    bear_cnt = sum(1 for a in news_items if a.get("sentiment_label") == "bearish")
    neut_cnt = len(news_items) - bull_cnt - bear_cnt

    soft_mood = _describe_sentiment_soft(avg_score, bull_cnt, bear_cnt)
    catalysts = _collect_catalyst_narrative(news_items, max_items=3)

    lines: list[str] = []

    # Paragraf pembuka yang jujur, spesifik mata uang, dan sesuai gaya pertanyaan
    if using_usd_proxy_only:
        lines.append(
            f"Saat ini belum ada berita domestik khusus untuk **{subject}** pada rilis terbaru di arsip live. "
            f"Namun karena pergerakan **{subject}** sangat dipengaruhi oleh faktor eksternal **Dolar AS (USD)**, "
            f"berikut gambaran sentimen USD yang saat ini {soft_mood}."
        )
    elif style == "cause_analysis":
        lines.append(
            f"Kalau kita telusuri dari pemberitaan terbaru yang secara khusus membahas **{subject}**, sentimen pasar saat ini {soft_mood}."
        )
        if catalysts:
            lines.append("")
            lines.append(
                f"**Faktor & Pemicu Utama:** Dinamika **{subject}** tersebut terutama didorong oleh {_join_id(catalysts)}."
            )
    elif style == "sentiment_outlook":
        lines.append(
            f"Berdasarkan rangkuman {len(news_items)} berita keuangan paling relevan mengenai **{subject}**, sentimen pasar secara keseluruhan {soft_mood} "
            f"(dengan komposisi **{bull_cnt} berita positif**, **{neut_cnt} netral**, dan **{bear_cnt} tertekan**, skor rata-rata `{avg_score:+.2f}`)."
        )
        if catalysts:
            lines.append("")
            lines.append(
                f"Tema yang paling banyak membentuk pandangan analis untuk **{subject}** meliputi {_join_id(catalysts)}."
            )
    elif style == "news_summary":
        lines.append(
            f"Berikut ringkasan perkembangan berita terbaru seputar **{subject}** yang berhasil saya kumpulkan. "
            f"Secara umum, nada pemberitaan yang beredar saat ini {soft_mood}."
        )
    else:
        lines.append(
            f"Terkait pertanyaan Anda mengenai **{subject}**, saya telah menelusuri berita keuangan dan kalender ekonomi yang paling relevan. "
            f"Secara umum, sentimen informasi yang berkembang saat ini {soft_mood}."
        )
        if catalysts:
            lines.append("")
            lines.append(f"Sorotan fundamental yang paling dominan berkisar pada {_join_id(catalysts, 'dan')}.")

    # Uraian detail berita yang relevan
    if news_items:
        lines.append("")
        section_title = (
            "**Konteks Eksternal Dolar AS (USD) yang Memengaruhi:**"
            if using_usd_proxy_only
            else f"**Rincian Berita Terbaru Seputar {subject}:**"
        )
        lines.append(section_title)
        lines.extend(_build_news_story_paragraphs(news_items, search_terms, limit=3))

    # Hubungkan dengan kalender ekonomi (pisahkan agenda mendatang vs sudah dirilis)
    upcoming_events = [e for e in events if e.get("status") != "released"]
    released_events = [e for e in events if e.get("status") == "released"]

    if upcoming_events:
        lines.append("")
        high_cnt = sum(1 for e in upcoming_events if (e.get("impact") or "").lower() == "high")
        cal_scope = "USD/Eksternal" if any(c in explicit_currencies for c in ("XAU", "IDR")) else subject
        cal_intro = (
            f"**Agenda Kalender Ekonomi Mendatang ({cal_scope} · {high_cnt} High Impact):**"
            if high_cnt > 0
            else f"**Jadwal Kalender Ekonomi Mendatang ({cal_scope}):**"
        )
        lines.extend(_build_calendar_section(upcoming_events[:3], intro=cal_intro, detailed=(style == "cause_analysis")))
    elif released_events:
        lines.append("")
        lines.extend(
            _build_calendar_section(
                released_events[:3],
                intro=f"**Rilis Data Ekonomi Terbaru ({subject} · Sudah Lewat):**",
                detailed=(style == "cause_analysis"),
            )
        )

    # Kesimpulan dinamis yang spesifik & kontekstual
    lines.append("")
    lines.append(
        _build_dynamic_conclusion(
            style=style,
            subject=subject,
            explicit_currencies=explicit_currencies,
            avg_score=avg_score,
            bull_cnt=bull_cnt,
            bear_cnt=bear_cnt,
            neut_cnt=neut_cnt,
            catalysts=catalysts,
            upcoming_events=upcoming_events,
            using_usd_proxy_only=using_usd_proxy_only,
        )
    )

    return "\n".join(lines)


def synthesize_pure_rag_response(
    user_query: str,
    retrieval: dict[str, Any],
) -> PureRAGSynthesisResult:
    """Menyusun jawaban alami, detail, dan kontekstual murni dari hasil retrieval RAG tanpa LLM."""
    style = retrieval.get("question_style", "general_qa")

    if style == "greeting":
        text = _build_greeting_response()
    elif style == "out_of_domain":
        text = _build_out_of_domain_response()
    elif style == "comparison":
        text = _build_comparison_response(retrieval)
    elif style == "event_analysis":
        text = _build_event_analysis_response(user_query, retrieval)
    elif style == "calendar_focus":
        text = _build_calendar_only_response(user_query, retrieval)
    else:
        text = _build_contextual_rag_response(user_query, retrieval)

    carried = retrieval.get("carried_context") or {}
    carried_line = (
        f"Memori Percakapan Terbawa: {carried}\n"
        if carried
        else ""
    )

    pipeline_summary = (
        f"Engine: FinNews RAG Synthesizer (Lokal)\n"
        f"Gaya Pertanyaan: {style} | Intent Retrieval: {retrieval.get('intent')}\n"
        f"{carried_line}"
        f"Aset Terdeteksi: {', '.join(retrieval.get('detected_currencies') or ['-'])}\n"
        f"Kata Kunci Pencarian (Cross-Lingual): {', '.join(retrieval.get('search_terms') or ['-'])}\n\n"
        f"{retrieval.get('context_text', '')}"
    )

    return PureRAGSynthesisResult(
        text=text,
        engine="pure-rag",
        pipeline_summary=pipeline_summary,
    )
