import React from "react";
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Calendar,
  ExternalLink,
  Flame,
  Newspaper,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

const CURRENCIES = ["ALL", "USD", "EUR", "GBP", "JPY", "XAU", "AUD", "CAD", "CHF", "NZD"];

export default function AnalyticsPanel({
  analytics,
  loading,
  selectedCurrency,
  onSelectCurrency,
}) {
  if (loading && !analytics) {
    return (
      <div className="p-6 sm:p-8 text-sm text-[#777777] bg-white h-full">
        Memuat analisis sentimen pasar...
      </div>
    );
  }

  const isFiltered = selectedCurrency && selectedCurrency !== "ALL";
  const dist = analytics?.sentiment_distribution || { bullish: 0, neutral: 0, bearish: 0 };
  const totalDist = dist.bullish + dist.neutral + dist.bearish;
  const bullPct = totalDist > 0 ? Math.round((dist.bullish / totalDist) * 100) : 0;
  const neutPct = totalDist > 0 ? Math.round((dist.neutral / totalDist) * 100) : 0;
  const bearPct = totalDist > 0 ? Math.max(0, 100 - bullPct - neutPct) : 0;

  return (
    <div className="h-full overflow-y-auto bg-white p-3.5 sm:p-6 lg:p-8">
      <div className="max-w-6xl mx-auto space-y-4 sm:space-y-7">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-2.5 sm:gap-4 pb-3 sm:pb-5 border-b border-[#CCF2F4]">
          <div className="hidden sm:block">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-700 bg-[#CCF2F4] px-2.5 py-1 rounded-full mb-2">
              <BarChart3 className="w-3 h-3" />
              Sentimen &amp; Radar Volatilitas · {isFiltered ? `Fokus ${selectedCurrency}` : "Semua Aset"}
            </span>
            <h2 className="text-2xl font-bold text-slate-900 tracking-tight">
              Analisis Pasar Forex {isFiltered ? `— ${selectedCurrency}` : ""}
            </h2>
          </div>

          <div className="w-full md:w-auto overflow-x-auto no-scrollbar">
            <div className="inline-flex sm:flex sm:flex-wrap gap-1 bg-[#F4F9F9] p-1 rounded-xl border border-[#CCF2F4]">
              {CURRENCIES.map((code) => (
                <button
                  key={code}
                  onClick={() => onSelectCurrency(code)}
                  className={`px-2.5 py-1 sm:py-1.5 rounded-lg font-mono text-[10.5px] sm:text-[11px] shrink-0 transition-all ${
                    selectedCurrency === code
                      ? "bg-[#A4EBF3] text-slate-900 font-semibold shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {code === "ALL" ? "SEMUA" : code}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Minimalist KPI Strip — sleek 2x2 on mobile */}
        <div className={`grid grid-cols-2 lg:grid-cols-4 gap-2.5 sm:gap-4 transition-opacity ${loading ? "opacity-60" : "opacity-100"}`}>
          {[
            {
              label: isFiltered ? `Sentimen ${selectedCurrency}` : "Sentimen Pasar",
              value: analytics?.overall_sentiment || "-",
              sub: `Skor ${analytics?.overall_score >= 0 ? "+" : ""}${analytics?.overall_score ?? 0}`,
              icon: Activity,
              accent: "bg-[#CCF2F4] text-slate-900",
            },
            {
              label: isFiltered ? `Berita ${selectedCurrency}` : "Berita Teranalisis",
              value: analytics?.total_articles ?? 0,
              sub: "Artikel live relevan",
              icon: Newspaper,
              accent: "bg-[#CCF2F4] text-slate-900",
            },
            {
              label: "Agenda Mendatang",
              value: analytics?.total_events ?? 0,
              sub: isFiltered
                ? selectedCurrency === "XAU"
                  ? "Event USD/XAU belum rilis"
                  : `Event ${selectedCurrency} belum rilis`
                : "Event belum rilis minggu ini",
              icon: Calendar,
              accent: "bg-[#CCF2F4] text-slate-900",
            },
            {
              label: "Risiko High-Impact",
              value: `${analytics?.high_impact_events_count ?? 0} Event`,
              sub: "Agenda berdampak tinggi mendatang",
              icon: AlertOctagon,
              accent: "bg-rose-50 text-rose-600 border border-rose-200",
            },
          ].map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div
                key={kpi.label}
                className="p-3 sm:p-4 rounded-xl sm:rounded-2xl bg-[#F4F9F9]/80 border border-[#CCF2F4] flex flex-col justify-between gap-1.5 sm:gap-2"
              >
                <div className="flex items-center justify-between text-[11px] sm:text-xs text-[#777777] gap-1">
                  <span className="truncate">{kpi.label}</span>
                  <span className={`w-6 h-6 sm:w-7 sm:h-7 rounded-md sm:rounded-lg flex items-center justify-center shrink-0 ${kpi.accent}`}>
                    <Icon className="w-3 h-3 sm:w-3.5 sm:h-3.5" />
                  </span>
                </div>
                <div className="text-[15px] sm:text-xl font-bold font-mono text-slate-900 truncate">
                  {kpi.value}
                </div>
                <div className="text-[10px] sm:text-[11px] text-[#888888] truncate">{kpi.sub}</div>
              </div>
            );
          })}
        </div>

        {/* Sentiment Distribution + Top Catalysts */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 sm:gap-6">
          <section className="lg:col-span-2 p-3.5 sm:p-5 rounded-xl sm:rounded-2xl bg-white border border-[#CCF2F4] shadow-[0_2px_12px_rgba(15,23,42,0.025)] space-y-4 sm:space-y-5">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Distribusi Sentimen Berita {isFiltered ? `(${selectedCurrency})` : ""}
              </h3>
              <div className="mt-3 h-2.5 rounded-full overflow-hidden flex bg-[#F4F9F9]">
                <div
                  style={{ width: `${bullPct}%` }}
                  className="bg-emerald-400 transition-all"
                  title={`Bullish ${bullPct}%`}
                />
                <div
                  style={{ width: `${neutPct}%` }}
                  className="bg-[#CCF2F4] transition-all"
                  title={`Neutral ${neutPct}%`}
                />
                <div
                  style={{ width: `${bearPct}%` }}
                  className="bg-rose-400 transition-all"
                  title={`Bearish ${bearPct}%`}
                />
              </div>
              <div className="mt-2.5 flex flex-wrap justify-between text-xs font-mono">
                <span className="text-emerald-700 font-medium">
                  Bullish {dist.bullish} ({bullPct}%)
                </span>
                <span className="text-[#777777]">
                  Neutral {dist.neutral} ({neutPct}%)
                </span>
                <span className="text-rose-600 font-medium">
                  Bearish {dist.bearish} ({bearPct}%)
                </span>
              </div>
            </div>

            <div className="pt-4 border-t border-[#F4F9F9] space-y-3.5">
              <h3 className="text-sm font-bold text-slate-900">
                Skor Sentimen {isFiltered ? selectedCurrency : "Per Mata Uang"} (-1.0 s/d +1.0)
              </h3>
              <div className="space-y-3">
                {(analytics?.currencies || []).map((c) => {
                  const pct = Math.min(100, Math.round(Math.abs(c.average_score) * 100));
                  const positive = c.average_score >= 0;
                  return (
                    <div
                      key={c.currency}
                      onClick={() => !isFiltered && onSelectCurrency(c.currency)}
                      className={`space-y-1.5 ${!isFiltered ? "cursor-pointer group" : ""}`}
                    >
                      <div className="flex items-center justify-between text-xs">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-slate-900 w-10 group-hover:underline">
                            {c.currency}
                          </span>
                          <span className="text-[#888888]">
                            {c.article_count} berita · {c.high_impact_events} high-impact mendatang
                          </span>
                        </div>
                        <span
                          className={`font-mono font-semibold ${
                            c.bias === "Bullish"
                              ? "text-emerald-700"
                              : c.bias === "Bearish"
                              ? "text-rose-600"
                              : "text-slate-600"
                          }`}
                        >
                          {c.average_score >= 0 ? "+" : ""}
                          {c.average_score.toFixed(2)} · {c.bias}
                        </span>
                      </div>
                      <div className="grid grid-cols-2 gap-0.5 h-2 bg-[#F4F9F9] rounded-full overflow-hidden">
                        <div className="flex justify-end">
                          {!positive && (
                            <div
                              style={{ width: `${pct}%` }}
                              className="bg-rose-400 rounded-l-full transition-all"
                            />
                          )}
                        </div>
                        <div className="flex justify-start">
                          {positive && (
                            <div
                              style={{ width: `${pct}%` }}
                              className="bg-[#A4EBF3] rounded-r-full transition-all"
                            />
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
                {(!analytics?.currencies || analytics.currencies.length === 0) && (
                  <p className="text-xs text-[#888888]">
                    Belum ada berita atau agenda mendatang untuk mata uang ini.
                  </p>
                )}
              </div>
            </div>
          </section>

          <section className="p-3.5 sm:p-5 rounded-xl sm:rounded-2xl bg-[#F4F9F9]/80 border border-[#CCF2F4] space-y-3 sm:space-y-4">
            <h3 className="text-[13px] sm:text-sm font-bold text-slate-900 flex items-center gap-1.5 sm:gap-2">
              <Flame className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-amber-600" />
              Katalis Dominan {isFiltered ? `(${selectedCurrency})` : ""}
            </h3>
            <div className="flex flex-wrap gap-1.5 sm:gap-2">
              {(analytics?.top_catalysts || []).map((cat) => (
                <div
                  key={cat.keyword}
                  className="inline-flex items-center gap-1.5 sm:gap-2 px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-full bg-white border border-[#CCF2F4] text-[11px] sm:text-xs shadow-sm"
                >
                  <span className="font-medium text-slate-800">{cat.keyword}</span>
                  <span className="font-mono text-[10px] font-bold text-slate-700 bg-[#CCF2F4] px-1.5 py-0.5 rounded-full">
                    {cat.mentions}
                  </span>
                </div>
              ))}
              {(!analytics?.top_catalysts || analytics.top_catalysts.length === 0) && (
                <p className="text-xs text-[#888888]">Belum ada kata kunci katalis dominan.</p>
              )}
            </div>
          </section>
        </div>

        {/* Detailed Section: Currency Breakdown (ALL) OR Filtered News & Upcoming Events (Single Currency) */}
        {isFiltered ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Filtered News Articles */}
            <section className="rounded-2xl bg-white border border-[#CCF2F4] p-5 shadow-[0_2px_12px_rgba(15,23,42,0.025)] space-y-3.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Newspaper className="w-4 h-4 text-slate-700" />
                  Berita Pendorong Sentimen {selectedCurrency}
                </h3>
                <span className="text-[11px] font-mono text-[#888888]">
                  {analytics?.recent_articles?.length || 0} terbaru
                </span>
              </div>

              {(analytics?.recent_articles || []).length === 0 ? (
                <p className="text-xs text-[#888888] py-4 text-center">
                  Belum ada berita khusus untuk {selectedCurrency} saat ini.
                </p>
              ) : (
                <div className="divide-y divide-[#F4F9F9]">
                  {analytics.recent_articles.map((art) => (
                    <div key={art.id} className="py-3 first:pt-0 last:pb-0 space-y-1">
                      <div className="flex items-center justify-between gap-2 text-[11px] text-[#777777]">
                        <span>
                          <strong className="text-slate-700">{art.source}</strong> ·{" "}
                          <span className="font-mono">{art.published_at?.slice(0, 16).replace("T", " ")}</span>
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                            art.sentiment_label === "bullish"
                              ? "bg-emerald-50 text-emerald-700"
                              : art.sentiment_label === "bearish"
                              ? "bg-rose-50 text-rose-700"
                              : "bg-[#F4F9F9] text-slate-600"
                          }`}
                        >
                          {art.sentiment_label} ({art.sentiment_score >= 0 ? "+" : ""}
                          {art.sentiment_score})
                        </span>
                      </div>
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold text-slate-900 leading-snug">{art.title}</p>
                        {art.url && (
                          <a
                            href={art.url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-[#AAAAAA] hover:text-slate-900 shrink-0 mt-0.5"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Filtered Upcoming Calendar Events */}
            <section className="rounded-2xl bg-white border border-[#CCF2F4] p-5 shadow-[0_2px_12px_rgba(15,23,42,0.025)] space-y-3.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Calendar className="w-4 h-4 text-slate-700" />
                  Agenda Mendatang {selectedCurrency === "XAU" ? "XAU / USD" : selectedCurrency}
                </h3>
                <span className="text-[11px] font-mono text-[#888888]">
                  {analytics?.upcoming_events?.length || 0} agenda
                </span>
              </div>

              {(analytics?.upcoming_events || []).length === 0 ? (
                <p className="text-xs text-[#888888] py-4 text-center">
                  Tidak ada agenda ekonomi mendatang untuk {selectedCurrency} dalam minggu ini.
                </p>
              ) : (
                <div className="divide-y divide-[#F4F9F9]">
                  {analytics.upcoming_events.map((ev) => {
                    const isHigh = (ev.impact || "").toLowerCase() === "high";
                    return (
                      <div
                        key={ev.id}
                        className="py-3 first:pt-0 last:pb-0 flex items-start justify-between gap-3 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="font-semibold text-slate-900">{ev.title}</div>
                          <div className="mt-1 flex flex-wrap gap-2.5 text-[11px] font-mono text-[#777777]">
                            <span>{ev.event_date}</span>
                            <span>Fcst {ev.forecast || "-"}</span>
                            <span>Prev {ev.previous || "-"}</span>
                          </div>
                        </div>
                        <span
                          className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                            isHigh
                              ? "bg-rose-50 text-rose-700 border-rose-200"
                              : "bg-[#F4F9F9] text-slate-600 border-[#CCF2F4]"
                          }`}
                        >
                          {ev.impact}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>
        ) : (
          <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(analytics?.currencies || []).map((c) => (
              <div
                key={c.currency}
                onClick={() => onSelectCurrency(c.currency)}
                className="p-4 rounded-2xl bg-white border border-[#CCF2F4] hover:border-[#A4EBF3] cursor-pointer transition-all flex flex-col justify-between gap-2.5 shadow-[0_2px_10px_rgba(15,23,42,0.02)]"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-base font-bold font-mono text-slate-900">{c.currency}</span>
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium ${
                        c.bias === "Bullish"
                          ? "bg-emerald-50 text-emerald-700"
                          : c.bias === "Bearish"
                          ? "bg-rose-50 text-rose-700"
                          : "bg-[#F4F9F9] text-slate-600"
                      }`}
                    >
                      {c.bias === "Bullish" && <TrendingUp className="w-3 h-3" />}
                      {c.bias === "Bearish" && <TrendingDown className="w-3 h-3" />}
                      {c.bias}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-[#888888]">
                    B:{c.bullish_count} · N:{c.neutral_count} · Be:{c.bearish_count}
                  </div>
                </div>
                {c.latest_headline ? (
                  <p className="text-xs text-slate-600 leading-relaxed line-clamp-2">
                    {c.latest_headline}
                  </p>
                ) : (
                  <p className="text-xs text-[#AAAAAA] italic">
                    Belum ada berita terbaru · {c.high_impact_events} agenda High-Impact mendatang
                  </p>
                )}
              </div>
            ))}
          </section>
        )}
      </div>
    </div>
  );
}
