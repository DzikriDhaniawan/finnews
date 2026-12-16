import React, { useEffect, useMemo, useState } from "react";
import {
  Calendar as CalendarIcon,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  List,
  Newspaper,
  RefreshCw,
  Search,
  Sparkles,
} from "lucide-react";

const CURRENCIES = ["ALL", "USD", "EUR", "GBP", "JPY", "XAU", "AUD", "CAD", "CHF", "NZD"];
const DAY_HEADERS = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];
const MONTH_NAMES_ID = [
  "Januari",
  "Februari",
  "Maret",
  "April",
  "Mei",
  "Juni",
  "Juli",
  "Agustus",
  "September",
  "Oktober",
  "November",
  "Desember",
];
const DAY_NAMES_ID = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];

function toDateKey(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, "0");
  const d = String(dateObj.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function extractDateKey(str) {
  if (!str) return null;
  const match = String(str).match(/^(\d{4}-\d{2}-\d{2})/);
  return match ? match[1] : null;
}

function extractTimeLabel(str) {
  if (!str) return "-";
  const match = String(str).match(/\d{4}-\d{2}-\d{2}[T\s](\d{2}:\d{2})/);
  return match ? `${match[1]} UTC` : "Sepanjang hari";
}

function isEventReleased(eventDateStr) {
  if (!eventDateStr) return false;
  const match = String(eventDateStr).match(/^(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2})/);
  if (!match) return false;
  const evMs = Date.parse(`${match[1]}T${match[2]}:00Z`);
  if (Number.isNaN(evMs)) return false;
  return evMs < Date.now();
}

function formatDateIndonesian(dateKey) {
  if (!dateKey) return "-";
  const [y, m, d] = dateKey.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  return `${DAY_NAMES_ID[dt.getDay()]}, ${d} ${MONTH_NAMES_ID[m - 1]} ${y}`;
}

function buildMonthCells(year, month) {
  const firstDay = new Date(year, month, 1);
  const startOffset = firstDay.getDay(); // 0 = Min
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const prevMonthDays = new Date(year, month, 0).getDate();

  const cells = [];
  for (let i = startOffset - 1; i >= 0; i--) {
    const dt = new Date(year, month - 1, prevMonthDays - i);
    cells.push({ dateKey: toDateKey(dt), dayNum: dt.getDate(), inMonth: false });
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const dt = new Date(year, month, d);
    cells.push({ dateKey: toDateKey(dt), dayNum: d, inMonth: true });
  }
  while (cells.length % 7 !== 0 || cells.length < 35) {
    const nextIdx = cells.length - (startOffset + daysInMonth) + 1;
    const dt = new Date(year, month + 1, nextIdx);
    cells.push({ dateKey: toDateKey(dt), dayNum: dt.getDate(), inMonth: false });
  }
  return cells;
}

function ImpactDot({ impact }) {
  const low = (impact || "").toLowerCase();
  if (low === "high") return <span className="w-1.5 h-1.5 rounded-full bg-rose-500 shrink-0" />;
  if (low === "medium") return <span className="w-1.5 h-1.5 rounded-full bg-amber-400 shrink-0" />;
  return <span className="w-1.5 h-1.5 rounded-full bg-[#AAAAAA] shrink-0" />;
}

function SentimentPill({ label, score }) {
  const cls =
    label === "bullish"
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : label === "bearish"
      ? "bg-rose-50 text-rose-700 border-rose-200"
      : "bg-[#F4F9F9] text-slate-600 border-[#CCF2F4]";
  return (
    <span className={`px-2 py-0.5 rounded-full border text-[10px] font-medium ${cls}`}>
      {label}
      {typeof score === "number" ? ` (${score >= 0 ? "+" : ""}${score})` : ""}
    </span>
  );
}

export default function DataHubPanel({
  news,
  events,
  loading,
  syncing,
  onSync,
  onFilterNews,
  onFilterEvents,
}) {
  const [subTab, setSubTab] = useState("calendar");
  const [calendarViewMode, setCalendarViewMode] = useState("grid"); // "grid" | "list"
  const [currency, setCurrency] = useState("ALL");
  const [sentiment, setSentiment] = useState("all");
  const [impact, setImpact] = useState("all");
  const [search, setSearch] = useState("");

  const todayKey = useMemo(() => toDateKey(new Date()), []);
  const [selectedDateKey, setSelectedDateKey] = useState(todayKey);
  const [viewMonth, setViewMonth] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() };
  });

  // Kelompokkan event & berita per tanggal YYYY-MM-DD
  const eventsByDate = useMemo(() => {
    const map = {};
    for (const ev of events || []) {
      const key = extractDateKey(ev.event_date);
      if (!key) continue;
      if (!map[key]) map[key] = [];
      map[key].push(ev);
    }
    // Urutkan High Impact duluan tiap tanggal
    const rank = { high: 1, medium: 2, low: 3, holiday: 4 };
    Object.keys(map).forEach((k) => {
      map[k].sort(
        (a, b) =>
          (rank[(a.impact || "").toLowerCase()] || 9) -
          (rank[(b.impact || "").toLowerCase()] || 9)
      );
    });
    return map;
  }, [events]);

  const newsByDate = useMemo(() => {
    const map = {};
    for (const art of news || []) {
      const key = extractDateKey(art.published_at);
      if (!key) continue;
      if (!map[key]) map[key] = [];
      map[key].push(art);
    }
    return map;
  }, [news]);

  // Jika hari ini belum ada event tapi tanggal lain ada, arahkan default ke tanggal terdekat yang punya event
  useEffect(() => {
    const keys = Object.keys(eventsByDate).sort();
    if (keys.length === 0) return;
    if (!eventsByDate[selectedDateKey]) {
      const nextOrToday = keys.find((k) => k >= todayKey) || keys[0];
      setSelectedDateKey(nextOrToday);
      const [y, m] = nextOrToday.split("-").map(Number);
      setViewMonth({ year: y, month: m - 1 });
    }
  }, [eventsByDate, todayKey]);

  const monthCells = useMemo(
    () => buildMonthCells(viewMonth.year, viewMonth.month),
    [viewMonth]
  );

  const selectedDayEvents = eventsByDate[selectedDateKey] || [];

  // Berita keuangan yang paling relevan dengan tanggal terpilih (berdasarkan tanggal yang sama atau mata uang event hari itu)
  const selectedDayRelatedNews = useMemo(() => {
    const sameDayNews = newsByDate[selectedDateKey] || [];
    const activeCurrencies = new Set(selectedDayEvents.map((e) => (e.country || "").toUpperCase()));

    const byCurrency = (news || []).filter((art) =>
      (art.currencies || []).some((c) => activeCurrencies.has(c))
    );

    const combined = [];
    const seen = new Set();
    for (const art of [...sameDayNews, ...byCurrency, ...(news || [])]) {
      if (seen.has(art.id)) continue;
      seen.add(art.id);
      combined.push(art);
      if (combined.length >= 5) break;
    }
    return combined;
  }, [news, newsByDate, selectedDateKey, selectedDayEvents]);

  const applyNewsFilter = (nextCurr = currency, nextSent = sentiment, nextQ = search) => {
    onFilterNews({ currency: nextCurr, sentiment: nextSent, q: nextQ });
  };

  const applyEventFilter = (nextCurr = currency, nextImpact = impact) => {
    onFilterEvents({ country: nextCurr, impact: nextImpact });
  };

  const shiftMonth = (delta) => {
    setViewMonth((prev) => {
      const dt = new Date(prev.year, prev.month + delta, 1);
      return { year: dt.getFullYear(), month: dt.getMonth() };
    });
  };

  const jumpToToday = () => {
    const now = new Date();
    setSelectedDateKey(toDateKey(now));
    setViewMonth({ year: now.getFullYear(), month: now.getMonth() });
  };

  return (
    <div className="h-full overflow-y-auto bg-white p-3 sm:p-6 lg:p-8">
      <div className="max-w-7xl mx-auto space-y-3.5 sm:space-y-6">
        {/* Desktop Header — hidden on mobile so content starts immediately */}
        <div className="hidden sm:flex flex-wrap items-end justify-between gap-4 pb-5 border-b border-[#CCF2F4]">
          <div>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-700 bg-[#CCF2F4] px-2.5 py-1 rounded-full mb-2">
              <Sparkles className="w-3 h-3" />
              Basis Data Live · Kalender &amp; Berita Keuangan
            </span>
            <h2 className="text-2xl font-bold text-slate-900 tracking-tight">
              Kalender Ekonomi &amp; Berita Forex
            </h2>
            <p className="text-xs text-[#777777] mt-1">
              Klik tanggal pada kalender untuk melihat detail rilis data ekonomi beserta berita keuangan terkait.
            </p>
          </div>

          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#A4EBF3] hover:bg-[#8ee2ec] text-slate-900 font-semibold text-xs transition-all disabled:opacity-60 shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Menyinkronkan..." : "Sinkronkan Live"}
          </button>
        </div>

        {/* Compact Navigation & Filter Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 sm:gap-3 p-2 sm:p-2.5 rounded-xl sm:rounded-2xl bg-[#F4F9F9] border border-[#CCF2F4]">
          <div className="grid grid-cols-2 sm:flex items-center gap-1">
            <button
              onClick={() => {
                setSubTab("calendar");
                applyEventFilter(currency, impact);
              }}
              className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-4 py-1.5 sm:py-2 rounded-lg sm:rounded-xl text-[11.5px] sm:text-xs font-semibold transition-all ${
                subTab === "calendar"
                  ? "bg-white text-slate-900 border border-[#A4EBF3] shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <CalendarIcon className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate">Kalender</span>
              <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-full bg-[#CCF2F4] text-slate-800">
                {events.length}
              </span>
            </button>
            <button
              onClick={() => {
                setSubTab("news");
                applyNewsFilter(currency, sentiment, search);
              }}
              className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-4 py-1.5 sm:py-2 rounded-lg sm:rounded-xl text-[11.5px] sm:text-xs font-semibold transition-all ${
                subTab === "news"
                  ? "bg-white text-slate-900 border border-[#A4EBF3] shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Newspaper className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate">Berita</span>
              <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-full bg-[#CCF2F4] text-slate-800">
                {news.length}
              </span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <select
              value={currency}
              onChange={(e) => {
                const val = e.target.value;
                setCurrency(val);
                if (subTab === "news") applyNewsFilter(val, sentiment, search);
                else applyEventFilter(val, impact);
              }}
              className="flex-1 sm:flex-none bg-white border border-[#CCF2F4] rounded-lg sm:rounded-xl px-2 sm:px-3 py-1.5 text-[11px] sm:text-xs font-mono text-slate-700 focus:outline-none focus:border-[#A4EBF3]"
            >
              {CURRENCIES.map((c) => (
                <option key={c} value={c}>
                  {c === "ALL" ? "Semua Aset" : c}
                </option>
              ))}
            </select>

            {subTab === "calendar" ? (
              <>
                <select
                  value={impact}
                  onChange={(e) => {
                    const val = e.target.value;
                    setImpact(val);
                    applyEventFilter(currency, val);
                  }}
                  className="flex-1 sm:flex-none bg-white border border-[#CCF2F4] rounded-lg sm:rounded-xl px-2 sm:px-3 py-1.5 text-[11px] sm:text-xs text-slate-700 focus:outline-none focus:border-[#A4EBF3]"
                >
                  <option value="all">Semua Dampak</option>
                  <option value="High">High Impact</option>
                  <option value="Medium">Medium Impact</option>
                  <option value="Low">Low Impact</option>
                </select>

                <div className="flex items-center bg-white border border-[#CCF2F4] rounded-lg sm:rounded-xl p-0.5 shrink-0">
                  <button
                    onClick={() => setCalendarViewMode("grid")}
                    className={`p-1.5 rounded-md sm:rounded-lg transition-colors ${
                      calendarViewMode === "grid"
                        ? "bg-[#CCF2F4] text-slate-900"
                        : "text-[#888888] hover:text-slate-700"
                    }`}
                    title="Tampilan Grid Kalender"
                  >
                    <CalendarIcon className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => setCalendarViewMode("list")}
                    className={`p-1.5 rounded-md sm:rounded-lg transition-colors ${
                      calendarViewMode === "list"
                        ? "bg-[#CCF2F4] text-slate-900"
                        : "text-[#888888] hover:text-slate-700"
                    }`}
                    title="Tampilan Daftar Timeline"
                  >
                    <List className="w-3.5 h-3.5" />
                  </button>
                </div>
              </>
            ) : (
              <>
                <select
                  value={sentiment}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSentiment(val);
                    applyNewsFilter(currency, val, search);
                  }}
                  className="flex-1 sm:flex-none bg-white border border-[#CCF2F4] rounded-lg sm:rounded-xl px-2 sm:px-3 py-1.5 text-[11px] sm:text-xs text-slate-700 focus:outline-none focus:border-[#A4EBF3]"
                >
                  <option value="all">Semua Sentimen</option>
                  <option value="bullish">Bullish</option>
                  <option value="neutral">Neutral</option>
                  <option value="bearish">Bearish</option>
                </select>

                <div className="flex items-center gap-1.5 w-full sm:w-auto bg-white border border-[#CCF2F4] focus-within:border-[#A4EBF3] rounded-lg sm:rounded-xl px-2.5 sm:px-3 py-1.5">
                  <Search className="w-3.5 h-3.5 text-[#AAAAAA] shrink-0" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      applyNewsFilter(currency, sentiment, e.target.value);
                    }}
                    placeholder="Cari berita..."
                    className="bg-transparent text-[11.5px] sm:text-xs text-slate-700 placeholder:text-[#AAAAAA] focus:outline-none flex-1 sm:w-40"
                  />
                </div>
              </>
            )}
          </div>
        </div>

        {/* Main View Content */}
        {loading ? (
          <div className="text-sm text-[#777777] py-12 text-center">Memuat data pasar...</div>
        ) : subTab === "calendar" ? (
          calendarViewMode === "grid" ? (
            /* VISUAL CALENDAR + SELECTED DAY DETAIL & RELATED FINANCIAL NEWS */
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
              {/* Left: Monthly Interactive Calendar */}
              <div className="xl:col-span-7 rounded-2xl bg-white border border-[#CCF2F4] shadow-[0_4px_20px_rgba(15,23,42,0.03)] overflow-hidden">
                {/* Calendar Month Toolbar */}
                <div className="px-3.5 sm:px-5 py-3.5 sm:py-4 bg-[#F4F9F9] border-b border-[#CCF2F4] flex flex-wrap items-center justify-between gap-2.5">
                  <div>
                    <h3 className="text-sm sm:text-base font-bold text-slate-900">
                      {MONTH_NAMES_ID[viewMonth.month]} {viewMonth.year}
                    </h3>
                    <div className="flex flex-wrap items-center gap-2.5 sm:gap-3 mt-1 text-[10px] sm:text-[11px] text-[#777777]">
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-rose-500" /> High
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-amber-400" /> Medium
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-[#A4EBF3]" /> Berita
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={jumpToToday}
                      className="px-2.5 py-1.5 rounded-lg bg-white hover:bg-[#CCF2F4] border border-[#CCF2F4] text-[11px] font-semibold text-slate-700 transition-colors"
                    >
                      Hari Ini
                    </button>
                    <button
                      onClick={() => shiftMonth(-1)}
                      className="p-1.5 rounded-lg bg-white hover:bg-[#CCF2F4] border border-[#CCF2F4] text-slate-700 transition-colors"
                      title="Bulan sebelumnya"
                    >
                      <ChevronLeft className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => shiftMonth(1)}
                      className="p-1.5 rounded-lg bg-white hover:bg-[#CCF2F4] border border-[#CCF2F4] text-slate-700 transition-colors"
                      title="Bulan berikutnya"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Day-of-week header */}
                <div className="grid grid-cols-7 border-b border-[#CCF2F4] bg-white">
                  {DAY_HEADERS.map((d) => (
                    <div
                      key={d}
                      className="py-2.5 text-center text-[11px] font-semibold uppercase tracking-wider text-[#888888]"
                    >
                      {d}
                    </div>
                  ))}
                </div>

                {/* Calendar Day Cells */}
                <div className="grid grid-cols-7 divide-x divide-y divide-[#F4F9F9]">
                  {monthCells.map((cell) => {
                    const dayEvents = eventsByDate[cell.dateKey] || [];
                    const dayNews = newsByDate[cell.dateKey] || [];
                    const isSelected = cell.dateKey === selectedDateKey;
                    const isToday = cell.dateKey === todayKey;
                    const highCnt = dayEvents.filter(
                      (e) => (e.impact || "").toLowerCase() === "high"
                    ).length;

                    return (
                      <button
                        key={cell.dateKey}
                        type="button"
                        onClick={() => setSelectedDateKey(cell.dateKey)}
                        className={`min-h-[44px] sm:min-h-[92px] p-1 sm:p-2 text-left flex flex-col justify-between transition-all relative ${
                          isSelected
                            ? "bg-[#CCF2F4]/55 ring-2 ring-inset ring-[#A4EBF3] z-10"
                            : cell.inMonth
                            ? "bg-white hover:bg-[#F4F9F9]"
                            : "bg-[#F4F9F9]/40 text-[#AAAAAA] hover:bg-[#F4F9F9]"
                        }`}
                      >
                        <div className="flex items-center justify-center sm:justify-between w-full">
                          <span
                            className={`w-5 h-5 sm:w-6 sm:h-6 rounded-full text-[11px] sm:text-xs flex items-center justify-center font-mono ${
                              isToday
                                ? "bg-[#A4EBF3] text-slate-900 font-bold"
                                : isSelected
                                ? "font-bold text-slate-900"
                                : cell.inMonth
                                ? "text-slate-700 font-medium"
                                : "text-[#AAAAAA]"
                            }`}
                          >
                            {cell.dayNum}
                          </span>

                          <div className="hidden sm:flex items-center gap-1">
                            {dayNews.length > 0 && (
                              <span
                                className="w-2 h-2 rounded-full bg-[#A4EBF3]"
                                title={`${dayNews.length} berita rilis`}
                              />
                            )}
                            {highCnt > 0 && (
                              <span className="text-[9px] font-mono font-bold px-1 rounded bg-rose-100 text-rose-700">
                                {highCnt}H
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Mobile compact dot indicators */}
                        <div className="flex sm:hidden items-center justify-center gap-1 mt-1 min-h-[10px]">
                          {highCnt > 0 && <span className="w-1.5 h-1.5 rounded-full bg-rose-500" />}
                          {dayEvents.length > highCnt && (
                            <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                          )}
                          {dayNews.length > 0 && (
                            <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3]" />
                          )}
                        </div>

                        {/* Desktop mini event previews inside calendar cell */}
                        <div className="hidden sm:block mt-1.5 space-y-1 w-full">
                          {dayEvents.slice(0, 2).map((ev) => (
                            <div
                              key={ev.id}
                              className="flex items-center gap-1 px-1.5 py-0.5 rounded-md bg-white/90 border border-[#CCF2F4] text-[10px] leading-tight truncate"
                            >
                              <ImpactDot impact={ev.impact} />
                              <span className="font-mono font-semibold text-slate-800 shrink-0">
                                {ev.country}
                              </span>
                              <span className="truncate text-slate-600">{ev.title}</span>
                            </div>
                          ))}
                          {dayEvents.length > 2 && (
                            <div className="text-[10px] font-medium text-[#777777] pl-1">
                              +{dayEvents.length - 2} agenda lagi
                            </div>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Right: Selected Day Economic Events + Related Financial News */}
              <div className="xl:col-span-5 space-y-5">
                {/* Day Header & Events Card */}
                <div className="rounded-xl sm:rounded-2xl bg-[#F4F9F9] border border-[#CCF2F4] p-3.5 sm:p-5 space-y-3 sm:space-y-4">
                  <div className="flex items-start justify-between gap-2 pb-2.5 sm:pb-3 border-b border-[#CCF2F4]">
                    <div>
                      <div className="text-[10px] sm:text-[11px] font-semibold uppercase tracking-wider text-[#888888]">
                        Detail Tanggal Terpilih
                      </div>
                      <h3 className="text-sm sm:text-base font-bold text-slate-900 mt-0.5">
                        {formatDateIndonesian(selectedDateKey)}
                      </h3>
                    </div>
                    <span className="px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-full bg-white border border-[#CCF2F4] text-[10.5px] sm:text-[11px] font-mono font-semibold text-slate-700">
                      {selectedDayEvents.length} agenda
                    </span>
                  </div>

                  {selectedDayEvents.length === 0 ? (
                    <div className="py-6 text-center rounded-xl bg-white border border-dashed border-[#CCF2F4] px-4">
                      <p className="text-xs font-medium text-slate-700">
                        Tidak ada jadwal rilis ekonomi pada tanggal ini.
                      </p>
                      <p className="text-[11px] text-[#888888] mt-1">
                        Pilih tanggal bertanda agenda pada kalender untuk melihat detail rilis data.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-2.5 max-h-[340px] overflow-y-auto pr-1">
                      {selectedDayEvents.map((ev) => {
                        const isHigh = (ev.impact || "").toLowerCase() === "high";
                        const isMed = (ev.impact || "").toLowerCase() === "medium";
                        return (
                          <div
                            key={ev.id}
                            className="p-3.5 rounded-xl bg-white border border-[#CCF2F4] hover:border-[#A4EBF3] transition-colors space-y-2 shadow-sm"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div className="flex items-center gap-2 min-w-0">
                                <span className="px-2 py-0.5 rounded-lg bg-[#CCF2F4] font-mono text-[11px] font-bold text-slate-900 shrink-0">
                                  {ev.country}
                                </span>
                                <span className="text-xs font-semibold text-slate-900 leading-snug">
                                  {ev.title}
                                </span>
                              </div>
                              <span
                                className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                                  isHigh
                                    ? "bg-rose-50 text-rose-700 border-rose-200"
                                    : isMed
                                    ? "bg-amber-50 text-amber-700 border-amber-200"
                                    : "bg-[#F4F9F9] text-slate-600 border-[#CCF2F4]"
                                }`}
                              >
                                {ev.impact}
                              </span>
                            </div>

                            <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-[#888888]">
                              <span className="inline-flex items-center gap-1.5">
                                <Clock className="w-3 h-3" />
                                <span>{extractTimeLabel(ev.event_date)}</span>
                              </span>
                              <span
                                className={`font-sans text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                                  isEventReleased(ev.event_date)
                                    ? "bg-[#F4F9F9] text-[#888888] border border-[#AAAAAA]/30"
                                    : "bg-[#CCF2F4] text-slate-800"
                                }`}
                              >
                                {isEventReleased(ev.event_date) ? "Sudah Rilis" : "Akan Datang"}
                              </span>
                            </div>

                            <div className="grid grid-cols-3 gap-2 pt-2 border-t border-[#F4F9F9] text-center">
                              <div className="rounded-lg bg-[#F4F9F9] py-1 px-2">
                                <div className="text-[10px] text-[#888888]">Forecast</div>
                                <div className="font-mono text-xs font-semibold text-slate-800">
                                  {ev.forecast || "-"}
                                </div>
                              </div>
                              <div className="rounded-lg bg-[#F4F9F9] py-1 px-2">
                                <div className="text-[10px] text-[#888888]">Previous</div>
                                <div className="font-mono text-xs font-semibold text-slate-600">
                                  {ev.previous || "-"}
                                </div>
                              </div>
                              <div className="rounded-lg bg-[#CCF2F4]/50 py-1 px-2">
                                <div className="text-[10px] text-slate-600">Actual</div>
                                <div className="font-mono text-xs font-bold text-emerald-700">
                                  {ev.actual || "-"}
                                </div>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Related Financial News for Selected Date */}
                <div className="rounded-xl sm:rounded-2xl bg-white border border-[#CCF2F4] p-3.5 sm:p-5 space-y-3 shadow-[0_4px_20px_rgba(15,23,42,0.03)]">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Newspaper className="w-4 h-4 text-slate-700" />
                      Berita Keuangan Terkait
                    </h4>
                    <span className="text-[11px] text-[#888888]">Konteks pasar</span>
                  </div>

                  <div className="divide-y divide-[#F4F9F9]">
                    {selectedDayRelatedNews.map((art) => (
                      <div key={art.id} className="py-3 first:pt-0 last:pb-0 space-y-1.5">
                        <div className="flex items-center justify-between gap-2 text-[11px]">
                          <div className="flex items-center gap-1.5 text-[#777777]">
                            <span className="font-semibold text-slate-700">{art.source}</span>
                            <span>·</span>
                            <span className="font-mono">
                              {art.published_at?.slice(0, 16).replace("T", " ")}
                            </span>
                          </div>
                          <SentimentPill label={art.sentiment_label} />
                        </div>

                        <div className="flex items-start justify-between gap-2">
                          <h5 className="text-xs font-semibold text-slate-900 leading-snug">
                            {art.title}
                          </h5>
                          {art.url && (
                            <a
                              href={art.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-[#AAAAAA] hover:text-slate-900 shrink-0 mt-0.5"
                              title="Baca berita"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                            </a>
                          )}
                        </div>

                        {art.summary && art.summary !== art.title && (
                          <p className="text-[11px] text-[#666666] leading-relaxed line-clamp-2">
                            {art.summary}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* GROUPED TIMELINE LIST MODE */
            <div className="space-y-5">
              {Object.keys(eventsByDate)
                .sort()
                .map((dateKey) => (
                  <div
                    key={dateKey}
                    className="rounded-2xl bg-white border border-[#CCF2F4] overflow-hidden shadow-sm"
                  >
                    <div className="px-5 py-3 bg-[#F4F9F9] border-b border-[#CCF2F4] flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-900">
                        {formatDateIndonesian(dateKey)}
                      </span>
                      <span className="text-[11px] font-mono text-[#777777]">
                        {eventsByDate[dateKey].length} agenda
                      </span>
                    </div>
                    <div className="divide-y divide-[#F4F9F9]">
                      {eventsByDate[dateKey].map((ev) => {
                        const isHigh = (ev.impact || "").toLowerCase() === "high";
                        return (
                          <div
                            key={ev.id}
                            className="px-5 py-3 flex flex-wrap items-center justify-between gap-3 hover:bg-[#F4F9F9]/60 transition-colors text-xs"
                          >
                            <div className="flex items-center gap-3 min-w-0">
                              <span className="font-mono text-[11px] text-[#888888] w-20 shrink-0">
                                {extractTimeLabel(ev.event_date)}
                              </span>
                              <span className="px-2 py-0.5 rounded-md bg-[#CCF2F4] font-mono font-bold text-slate-900 text-[11px]">
                                {ev.country}
                              </span>
                              <span className="font-medium text-slate-900">{ev.title}</span>
                            </div>
                            <div className="flex items-center gap-3 font-mono text-[11px]">
                              <span className="text-[#777777]">Fcst: {ev.forecast || "-"}</span>
                              <span className="text-[#888888]">Prev: {ev.previous || "-"}</span>
                              <span className="text-emerald-700 font-semibold">
                                Act: {ev.actual || "-"}
                              </span>
                              <span
                                className={`px-2 py-0.5 rounded-full text-[10px] font-sans font-semibold border ${
                                  isHigh
                                    ? "bg-rose-50 text-rose-700 border-rose-200"
                                    : "bg-[#F4F9F9] text-slate-600 border-[#CCF2F4]"
                                }`}
                              >
                                {ev.impact}
                              </span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
            </div>
          )
        ) : (
          /* EDITORIAL NEWS FEED */
          <div className="space-y-5">
            {news.length > 0 && (
              <article className="p-6 rounded-2xl bg-gradient-to-br from-[#F4F9F9] to-white border border-[#CCF2F4] hover:border-[#A4EBF3] transition-all shadow-[0_4px_20px_rgba(15,23,42,0.03)] space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full bg-[#A4EBF3] text-slate-900 font-semibold text-[11px]">
                      Berita Terbaru
                    </span>
                    <span className="font-semibold text-slate-700">{news[0].source}</span>
                    <span className="text-[#AAAAAA]">·</span>
                    <span className="font-mono text-[#777777]">
                      {news[0].published_at?.slice(0, 16).replace("T", " ")} UTC
                    </span>
                  </div>
                  <SentimentPill label={news[0].sentiment_label} score={news[0].sentiment_score} />
                </div>

                <h3 className="text-lg font-bold text-slate-900 leading-snug">{news[0].title}</h3>
                {news[0].summary && news[0].summary !== news[0].title && (
                  <p className="text-sm text-slate-600 leading-relaxed">{news[0].summary}</p>
                )}

                <div className="pt-2 flex items-center justify-between gap-3">
                  <div className="flex flex-wrap gap-1.5">
                    {(news[0].currencies || []).map((c) => (
                      <span
                        key={c}
                        className="px-2 py-0.5 rounded-md bg-[#CCF2F4] text-slate-800 font-mono text-[11px] font-semibold"
                      >
                        {c}
                      </span>
                    ))}
                  </div>
                  {news[0].url && (
                    <a
                      href={news[0].url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800 hover:underline"
                    >
                      Baca selengkapnya <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              </article>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {news.slice(1).map((art) => (
                <article
                  key={art.id}
                  className="p-4 rounded-2xl bg-white hover:bg-[#F4F9F9]/70 border border-[#CCF2F4] hover:border-[#A4EBF3] transition-all flex flex-col justify-between gap-3 shadow-[0_2px_10px_rgba(15,23,42,0.025)]"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2 text-[11px] text-[#777777]">
                      <span className="font-semibold text-slate-700 truncate">{art.source}</span>
                      <span className="font-mono shrink-0">
                        {art.published_at?.slice(5, 16).replace("T", " ")}
                      </span>
                    </div>
                    <h4 className="text-[13px] font-semibold text-slate-900 leading-snug line-clamp-3">
                      {art.title}
                    </h4>
                    {art.summary && art.summary !== art.title && (
                      <p className="text-xs text-[#666666] leading-relaxed line-clamp-2">
                        {art.summary}
                      </p>
                    )}
                  </div>

                  <div className="pt-2.5 border-t border-[#F4F9F9] flex items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1">
                      {(art.currencies || []).slice(0, 3).map((c) => (
                        <span
                          key={c}
                          className="px-1.5 py-0.5 rounded bg-[#CCF2F4]/80 text-slate-800 font-mono text-[10px] font-medium"
                        >
                          {c}
                        </span>
                      ))}
                      <SentimentPill label={art.sentiment_label} />
                    </div>
                    {art.url && (
                      <a
                        href={art.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#AAAAAA] hover:text-slate-900 p-1"
                        title="Buka sumber"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
