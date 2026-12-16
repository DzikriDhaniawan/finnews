import React from "react";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Clock,
  Minus,
  RefreshCw,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

function BiasBadge({ bias }) {
  const lowered = (bias || "").toLowerCase();
  if (lowered.includes("bullish")) {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
        <TrendingUp className="w-3 h-3" />
        {bias}
      </span>
    );
  }
  if (lowered.includes("bearish")) {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
        <TrendingDown className="w-3 h-3" />
        {bias}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#F4F9F9] text-slate-600 border border-[#CCF2F4]">
      <Minus className="w-3 h-3" />
      {bias || "Neutral"}
    </span>
  );
}

export default function DailyBriefingPanel({
  briefing,
  history,
  loading,
  regenerating,
  onRegenerate,
  onSelectBriefing,
}) {
  if (loading && !briefing) {
    return (
      <div className="p-6 sm:p-8 text-sm text-[#777777] bg-white h-full">
        Memuat ringkasan harian otomatis...
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto bg-white p-3.5 sm:p-6 lg:p-8">
      <div className="max-w-6xl mx-auto space-y-4 sm:space-y-7">
        {/* Clean Editorial Header */}
        <div className="flex flex-wrap items-end justify-between gap-2.5 sm:gap-4 pb-3.5 sm:pb-5 border-b border-[#CCF2F4]">
          <div className="space-y-1 sm:space-y-2">
            <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-700 bg-[#CCF2F4] px-2.5 py-1 rounded-full">
              <Sparkles className="w-3 h-3" />
              Ringkasan Harian Otomatis
            </span>
            <h2 className="text-[15px] sm:text-2xl font-bold text-slate-900 tracking-tight leading-snug">
              {briefing?.headline || "Daily Market Briefing"}
            </h2>
            <div className="flex flex-wrap items-center gap-2 text-[11px] sm:text-xs text-[#777777]">
              <span className="inline-flex items-center gap-1 font-mono">
                <Clock className="w-3 h-3 sm:w-3.5 sm:h-3.5" />
                {briefing?.briefing_date}
              </span>
              <span className="text-[#AAAAAA]">·</span>
              <span>{briefing?.sources_count || 0} sumber</span>
              <span className="hidden sm:inline text-[#AAAAAA]">·</span>
              <span className="hidden sm:inline font-mono text-[11px] text-slate-600">
                {briefing?.generated_by}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            {history?.length > 1 && (
              <select
                value={briefing?.briefing_date || ""}
                onChange={(e) => {
                  const chosen = history.find((h) => h.briefing_date === e.target.value);
                  if (chosen) onSelectBriefing(chosen);
                }}
                className="flex-1 sm:flex-none bg-[#F4F9F9] border border-[#CCF2F4] rounded-lg sm:rounded-xl px-2.5 sm:px-3 py-1.5 sm:py-2 text-[11px] sm:text-xs font-mono text-slate-700 focus:outline-none focus:border-[#A4EBF3]"
              >
                {history.map((item) => (
                  <option key={item.briefing_date} value={item.briefing_date}>
                    {item.briefing_date}
                  </option>
                ))}
              </select>
            )}

            <button
              onClick={onRegenerate}
              disabled={regenerating}
              className="flex-1 sm:flex-none inline-flex items-center justify-center gap-1.5 sm:gap-2 px-3 sm:px-4 py-1.5 sm:py-2.5 rounded-lg sm:rounded-xl bg-[#A4EBF3] hover:bg-[#8ee2ec] text-slate-900 font-semibold text-[11.5px] sm:text-xs transition-all disabled:opacity-60 shadow-sm"
            >
              <RefreshCw className={`w-3 h-3 sm:w-3.5 sm:h-3.5 ${regenerating ? "animate-spin" : ""}`} />
              {regenerating ? "Menyusun..." : "Perbarui"}
            </button>
          </div>
        </div>

        {/* Hero Executive Summary */}
        <section className="p-3.5 sm:p-6 rounded-xl sm:rounded-2xl bg-gradient-to-br from-[#F4F9F9] via-white to-[#CCF2F4]/25 border border-[#CCF2F4] shadow-[0_4px_20px_rgba(15,23,42,0.03)] space-y-2 sm:space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-[10.5px] sm:text-xs font-bold uppercase tracking-wider text-[#777777]">
              Ringkasan Eksekutif Hari Ini
            </h3>
            <BiasBadge bias={briefing?.market_mood} />
          </div>
          <p className="text-[13px] sm:text-[15px] text-slate-700 leading-[1.7]">
            {briefing?.executive_summary}
          </p>
        </section>

        {/* Two-column Highlights & Priority Events */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-6">
          <section className="rounded-xl sm:rounded-2xl bg-white border border-[#CCF2F4] p-3.5 sm:p-5 shadow-[0_2px_12px_rgba(15,23,42,0.025)] space-y-3 sm:space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-[13px] sm:text-sm font-bold text-slate-900 flex items-center gap-1.5 sm:gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-slate-700" />
                Sorotan Berita Utama
              </h3>
              <span className="text-[10.5px] sm:text-[11px] text-[#888888]">Top 5 terbaru</span>
            </div>

            <div className="divide-y divide-[#F4F9F9]">
              {(briefing?.key_highlights || []).map((point, idx) => (
                <div key={idx} className="py-2.5 sm:py-3 first:pt-0 last:pb-0 flex items-start gap-2.5 sm:gap-3 text-xs">
                  <span className="font-mono text-[10px] sm:text-[11px] text-slate-800 bg-[#CCF2F4] w-5 h-5 sm:w-6 sm:h-6 rounded-md sm:rounded-lg flex items-center justify-center shrink-0 font-semibold">
                    {idx + 1}
                  </span>
                  <span className="text-slate-700 leading-relaxed">{point}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl sm:rounded-2xl bg-white border border-[#CCF2F4] p-3.5 sm:p-5 shadow-[0_2px_12px_rgba(15,23,42,0.025)] space-y-3 sm:space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-[13px] sm:text-sm font-bold text-slate-900 flex items-center gap-1.5 sm:gap-2">
                <AlertTriangle className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-amber-600" />
                Agenda Kalender Prioritas
              </h3>
              <CalendarClock className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-[#AAAAAA]" />
            </div>

            <div className="divide-y divide-[#F4F9F9]">
              {(briefing?.high_impact_events || []).map((ev, idx) => {
                const isHigh = (ev.impact || "").toLowerCase() === "high";
                return (
                  <div
                    key={idx}
                    className="py-3 first:pt-0 last:pb-0 flex items-start justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] font-bold text-slate-900 px-2 py-0.5 rounded-md bg-[#CCF2F4]">
                          {ev.country}
                        </span>
                        <span className="text-xs font-semibold text-slate-900 truncate">
                          {ev.title}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-3 text-[11px] font-mono text-[#777777]">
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
          </section>
        </div>

        {/* Currency Outlooks Grid */}
        <section className="space-y-3.5">
          <h3 className="text-sm font-bold text-slate-900">Outlook Per Mata Uang</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {(briefing?.currency_outlooks || []).map((item) => (
              <div
                key={item.currency}
                className="p-4 rounded-2xl bg-[#F4F9F9]/70 hover:bg-white border border-[#CCF2F4] hover:border-[#A4EBF3] transition-all space-y-2.5 shadow-[0_2px_10px_rgba(15,23,42,0.02)]"
              >
                <div className="flex items-center justify-between">
                  <span className="text-base font-bold font-mono text-slate-900">
                    {item.currency}
                  </span>
                  <BiasBadge bias={item.bias} />
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">{item.summary}</p>
                {item.latest_headline && (
                  <div className="pt-2 border-t border-[#CCF2F4]/60 text-[11px] text-[#777777] line-clamp-2">
                    {item.latest_headline}
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
