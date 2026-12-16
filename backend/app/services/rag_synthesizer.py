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
            f"Untuk **{top['title']} ({top['country']})**, jadwal rilisnya adalah **`{top['event_date']}`**{rel}, {num_part}."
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
            f"Tercatat **{len(events)} jadwal relevan**, termasuk **{len(high_events)} rilis berdampak tinggi (*High Impact*)**:"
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
    elif style == "calendar_focus":
        text = _build_calendar_only_response(user_query, retrieval)
    else:
        text = _build_contextual_rag_response(user_query, retrieval)

    pipeline_summary = (
        f"Engine: FinNews RAG Synthesizer (Lokal)\n"
        f"Gaya Pertanyaan: {style} | Intent Retrieval: {retrieval.get('intent')}\n"
        f"Aset Terdeteksi: {', '.join(retrieval.get('detected_currencies') or ['-'])}\n"
        f"Kata Kunci Pencarian (Cross-Lingual): {', '.join(retrieval.get('search_terms') or ['-'])}\n\n"
        f"{retrieval.get('context_text', '')}"
    )

    return PureRAGSynthesisResult(
        text=text,
        engine="pure-rag",
        pipeline_summary=pipeline_summary,
    )
