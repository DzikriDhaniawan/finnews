import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Bot,
  Calendar,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Layers,
  Newspaper,
  Sparkles,
  User,
} from "lucide-react";

const CURRENCIES = ["ALL", "USD", "EUR", "GBP", "JPY", "XAU", "AUD", "CAD", "CHF"];

const QUICK_PROMPTS = [
  {
    tag: "Sentimen",
    text: "Bagaimana sentimen USD dan arah suku bunga The Fed hari ini?",
  },
  {
    tag: "Kalender",
    text: "Ada jadwal kalender ekonomi High Impact apa saja minggu ini?",
  },
  {
    tag: "Analisis",
    text: "Kenapa emas (XAU/USD) bergerak hari ini dan apa faktor utamanya?",
  },
  {
    tag: "Komparasi",
    text: "Bandingkan prospek EUR/USD dan GBP/USD berdasarkan berita terbaru",
  },
];

function renderFormattedText(text) {
  return text.split("\n").map((line, i) => {
    if (!line.trim()) {
      return <div key={i} className="h-2.5" />;
    }
    const isQuote = line.startsWith("> ");
    const isBullet = line.trim().startsWith("- ");
    const cleanLine = isQuote ? line.slice(2) : isBullet ? line.trim().slice(2) : line;

    const parts = cleanLine.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
    const rendered = parts.map((part, idx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={idx} className="font-semibold text-slate-900">
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
        return (
          <em key={idx} className="italic text-slate-600">
            {part.slice(1, -1)}
          </em>
        );
      }
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code
            key={idx}
            className="px-1.5 py-0.5 rounded-md bg-[#CCF2F4]/70 text-slate-800 font-mono text-[12px]"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });

    if (isQuote) {
      return (
        <div
          key={i}
          className="mt-2 pl-3 border-l-2 border-[#A4EBF3] text-xs text-slate-600 italic py-1"
        >
          {rendered}
        </div>
      );
    }

    if (isBullet) {
      return (
        <div key={i} className="flex gap-2.5 pl-1 leading-relaxed">
          <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3] shrink-0 mt-2.5" />
          <span className="flex-1">{rendered}</span>
        </div>
      );
    }

    return (
      <p key={i} className="leading-[1.7]">
        {rendered}
      </p>
    );
  });
}

function MinimalSourcesBar({ citations = [], ragContext = {} }) {
  const [expanded, setExpanded] = useState(false);
  const [showPipeline, setShowPipeline] = useState(false);

  const hasCitations = citations.length > 0;
  const hasPipeline = Boolean(ragContext?.prepared_prompt);
  if (!hasCitations && !hasPipeline) return null;

  const previewItems = citations.slice(0, 3);
  const remainingCount = Math.max(0, citations.length - previewItems.length);

  return (
    <div className="mt-4 pt-3 border-t border-[#CCF2F4]/80 space-y-2.5">
      {/* Ultra-compact single row: source pills + subtle pipeline toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5 min-w-0">
          {previewItems.map((cit, idx) => {
            const isNews = cit.type === "news";
            const sentiment = cit.metadata?.sentiment_label;
            const impact = cit.metadata?.impact;
            const dotColor = isNews
              ? sentiment === "bullish"
                ? "bg-emerald-500"
                : sentiment === "bearish"
                ? "bg-rose-500"
                : "bg-[#AAAAAA]"
              : impact === "High"
              ? "bg-rose-500"
              : "bg-[#A4EBF3]";

            const chipContent = (
              <span className="inline-flex items-center gap-1 max-w-[135px] sm:max-w-[210px] px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full bg-white hover:bg-[#CCF2F4]/50 border border-[#CCF2F4] text-[10.5px] sm:text-[11px] text-slate-700 transition-colors">
                <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor}`} />
                {isNews ? (
                  <Newspaper className="w-2.5 h-2.5 sm:w-3 sm:h-3 text-[#888888] shrink-0" />
                ) : (
                  <Calendar className="w-2.5 h-2.5 sm:w-3 sm:h-3 text-[#888888] shrink-0" />
                )}
                <span className="truncate font-medium">{cit.title}</span>
              </span>
            );

            return cit.url ? (
              <a
                key={`${cit.type}-${cit.id}-${idx}`}
                href={cit.url}
                target="_blank"
                rel="noreferrer"
                title={`${cit.source} — ${cit.title}`}
              >
                {chipContent}
              </a>
            ) : (
              <button
                key={`${cit.type}-${cit.id}-${idx}`}
                type="button"
                onClick={() => setExpanded((v) => !v)}
                title={`${cit.source} — ${cit.title}`}
              >
                {chipContent}
              </button>
            );
          })}

          {hasCitations && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#F4F9F9] hover:bg-[#CCF2F4] border border-[#CCF2F4] text-[11px] font-medium text-slate-600 transition-colors"
            >
              {remainingCount > 0 && !expanded
                ? `+${remainingCount} sumber`
                : expanded
                ? "Tutup sumber"
                : `${citations.length} sumber`}
              {expanded ? (
                <ChevronUp className="w-3 h-3" />
              ) : (
                <ChevronDown className="w-3 h-3" />
              )}
            </button>
          )}
        </div>

        {hasPipeline && (
          <button
            type="button"
            onClick={() => setShowPipeline((v) => !v)}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium transition-colors ${
              showPipeline
                ? "bg-[#CCF2F4] text-slate-900"
                : "text-[#888888] hover:text-slate-700 hover:bg-white"
            }`}
          >
            <Layers className="w-3 h-3" />
            <span>RAG</span>
          </button>
        )}
      </div>

      {/* Expandable clean minimalist source list */}
      {expanded && hasCitations && (
        <div className="rounded-xl bg-white border border-[#CCF2F4] divide-y divide-[#F4F9F9] overflow-hidden">
          {citations.map((cit, idx) => {
            const isNews = cit.type === "news";
            const meta = cit.metadata || {};
            return (
              <div
                key={`row-${cit.type}-${cit.id}-${idx}`}
                className="px-3 py-2 flex items-center justify-between gap-3 text-xs hover:bg-[#F4F9F9]/70 transition-colors"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span className="text-[10px] font-mono text-[#AAAAAA] w-4 shrink-0">
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  {isNews ? (
                    <Newspaper className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                  ) : (
                    <Calendar className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                  )}
                  <div className="min-w-0">
                    <div className="font-medium text-slate-800 truncate">{cit.title}</div>
                    <div className="text-[11px] text-[#888888] flex flex-wrap items-center gap-1.5">
                      <span>{cit.source}</span>
                      <span>·</span>
                      <span className="font-mono">{cit.date?.slice(0, 16).replace("T", " ")}</span>
                      {!isNews && (meta.forecast || meta.previous) && (
                        <>
                          <span>·</span>
                          <span className="font-mono text-slate-600">
                            Fcst {meta.forecast || "-"} / Prev {meta.previous || "-"}
                            {meta.actual ? ` / Act ${meta.actual}` : ""}
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                      isNews
                        ? meta.sentiment_label === "bullish"
                          ? "bg-emerald-50 text-emerald-700"
                          : meta.sentiment_label === "bearish"
                          ? "bg-rose-50 text-rose-700"
                          : "bg-[#F4F9F9] text-slate-600"
                        : meta.impact === "High"
                        ? "bg-rose-50 text-rose-700"
                        : "bg-[#CCF2F4] text-slate-700"
                    }`}
                  >
                    {isNews ? meta.sentiment_label || "neutral" : meta.impact || "Medium"}
                  </span>

                  {cit.url && (
                    <a
                      href={cit.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#AAAAAA] hover:text-slate-800 p-1"
                      title="Buka berita"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Expandable RAG Pipeline Drawer */}
      {showPipeline && hasPipeline && (
        <div className="p-3 rounded-xl bg-white border border-[#CCF2F4] space-y-2">
          <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-mono">
            <span className="px-2 py-0.5 rounded-full bg-[#F4F9F9] text-slate-600 border border-[#CCF2F4]">
              style: {ragContext.question_style || "general"}
            </span>
            <span className="px-2 py-0.5 rounded-full bg-[#F4F9F9] text-slate-600 border border-[#CCF2F4]">
              intent: {ragContext.intent}
            </span>
            {(ragContext.detected_currencies || []).map((c) => (
              <span key={c} className="px-2 py-0.5 rounded-full bg-[#CCF2F4] text-slate-800">
                {c}
              </span>
            ))}
          </div>
          <pre className="p-2.5 rounded-lg bg-[#F4F9F9] text-[11px] font-mono text-slate-600 whitespace-pre-wrap max-h-52 overflow-y-auto leading-relaxed">
            {ragContext.prepared_prompt}
          </pre>
        </div>
      )}
    </div>
  );
}

function StreamingAssistantBubble({
  msg,
  isStreaming,
  onStreamingComplete,
  onScrollTick,
}) {
  const fullText = msg.content || "";
  const complexity = msg.rag_context?.complexity_level || "medium";
  const [visibleLen, setVisibleLen] = useState(isStreaming ? 0 : fullText.length);

  useEffect(() => {
    if (!isStreaming) {
      setVisibleLen(fullText.length);
      return;
    }

    setVisibleLen(0);
    let current = 0;
    let cancelled = false;
    let timerId = null;

    // Kecepatan streaming terasa alami seperti token LLM (sedikit lebih tenang untuk jawaban kompleks)
    const baseDelay = complexity === "complex" ? 28 : complexity === "medium" ? 24 : 18;
    const minChunk = complexity === "complex" ? 5 : 7;
    const maxChunk = complexity === "complex" ? 14 : 18;

    const step = () => {
      if (cancelled) return;
      const chunkSize = minChunk + Math.floor(Math.random() * (maxChunk - minChunk + 1));
      let next = Math.min(fullText.length, current + chunkSize);

      // Usahakan berhenti di batas kata agar teks tidak terpotong di tengah kata
      while (next < fullText.length && fullText[next] !== " " && fullText[next] !== "\n" && next - current < maxChunk + 8) {
        next += 1;
      }

      const addedSlice = fullText.slice(current, next);
      current = next;
      setVisibleLen(current);
      if (onScrollTick) onScrollTick();

      if (current >= fullText.length) {
        if (onStreamingComplete) onStreamingComplete();
        return;
      }

      // Sedikit jeda mikro saat pindah paragraf atau akhir kalimat
      const extraPause = addedSlice.includes("\n")
        ? 55
        : /[.!?]\s*$/.test(addedSlice)
        ? 40
        : 0;

      timerId = setTimeout(step, baseDelay + extraPause);
    };

    timerId = setTimeout(step, 80);

    return () => {
      cancelled = true;
      if (timerId) clearTimeout(timerId);
    };
  }, [isStreaming, fullText, complexity]);

  const currentlyTyping = isStreaming && visibleLen < fullText.length;
  const displayedText = currentlyTyping ? fullText.slice(0, visibleLen) : fullText;

  return (
    <div className="flex-1 min-w-0 rounded-2xl rounded-tl-md px-3.5 py-3 sm:px-5 sm:py-4 bg-[#F4F9F9]/80 border border-[#CCF2F4]/80 text-slate-700 text-[13.5px] sm:text-[14px]">
      <div className="space-y-1">
        {renderFormattedText(displayedText)}
        {currentlyTyping && (
          <span className="inline-block w-2 h-4 ml-0.5 align-middle bg-[#A4EBF3] rounded-sm animate-pulse" />
        )}
      </div>

      {currentlyTyping ? (
        <div className="mt-3 pt-2 border-t border-[#CCF2F4]/60 flex items-center justify-between text-[11px] text-[#888888]">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3] animate-ping" />
            Menyusun jawaban...
          </span>
          <button
            type="button"
            onClick={() => {
              setVisibleLen(fullText.length);
              if (onStreamingComplete) onStreamingComplete();
            }}
            className="text-slate-600 hover:text-slate-900 font-medium underline underline-offset-2"
          >
            Tampilkan langsung
          </button>
        </div>
      ) : (
        <MinimalSourcesBar citations={msg.citations} ragContext={msg.rag_context} />
      )}
    </div>
  );
}

export default function ChatPanel({
  messages,
  sending,
  thinkingHint,
  streamingMessageId,
  onStreamingComplete,
  onSendMessage,
  currencyFilter,
  onChangeCurrencyFilter,
}) {
  const [input, setInput] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    onSendMessage(trimmed);
    setInput("");
  };

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Minimalist Top Bar — frameless slim currency strip on mobile */}
      <header className="px-3 sm:px-6 lg:px-7 py-2 sm:py-3.5 border-b border-[#CCF2F4]/70 bg-white/95 backdrop-blur flex items-center justify-between gap-2">
        <div className="hidden sm:flex items-center gap-2.5">
          <span className="w-7 h-7 rounded-xl bg-[#CCF2F4] flex items-center justify-center shrink-0">
            <Bot className="w-4 h-4 text-slate-900" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-slate-900 leading-tight">
              Asisten Berita Forex &amp; Kalender
            </h2>
            <p className="text-[11px] text-[#888888]">Pencarian Berita Keuangan &amp; Agenda Ekonomi</p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 w-full sm:w-auto overflow-x-auto no-scrollbar">
          {/* Mobile frameless pill strip */}
          <div className="flex sm:hidden items-center gap-1.5 shrink-0">
            {CURRENCIES.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => onChangeCurrencyFilter(c)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-mono shrink-0 transition-all border ${
                  currencyFilter === c
                    ? "bg-[#A4EBF3] border-[#A4EBF3] text-slate-900 font-semibold"
                    : "bg-[#F4F9F9] border-[#CCF2F4]/80 text-slate-600"
                }`}
              >
                {c === "ALL" ? "Semua" : c}
              </button>
            ))}
          </div>

          {/* Desktop segmented pill bar */}
          <div className="hidden sm:flex items-center gap-1 bg-[#F4F9F9] p-1 rounded-xl border border-[#CCF2F4] shrink-0">
            {["ALL", "USD", "EUR", "GBP", "JPY", "XAU"].map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => onChangeCurrencyFilter(c)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-mono shrink-0 transition-all ${
                  currencyFilter === c
                    ? "bg-[#A4EBF3] text-slate-900 font-semibold shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {c === "ALL" ? "Semua" : c}
              </button>
            ))}
            <select
              value={CURRENCIES.includes(currencyFilter) ? currencyFilter : "ALL"}
              onChange={(e) => onChangeCurrencyFilter(e.target.value)}
              className="bg-transparent px-1.5 py-1 text-[11px] font-mono text-slate-600 focus:outline-none cursor-pointer shrink-0"
              title="Pilih mata uang lainnya"
            >
              {CURRENCIES.map((c) => (
                <option key={c} value={c}>
                  {c === "ALL" ? "Lainnya" : c}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      {/* Messages Area */}
      <div className="flex-1 min-h-0 overflow-y-auto px-3 sm:px-6 py-3.5 sm:py-7">
        <div className="max-w-3xl mx-auto space-y-3.5 sm:space-y-6">
          {messages.length === 0 ? (
            <div className="py-3 sm:py-12 space-y-4 sm:space-y-8">
              <div className="text-center space-y-2 sm:space-y-3 max-w-lg mx-auto px-2">
                <div className="w-9 h-9 sm:w-12 sm:h-12 mx-auto rounded-xl sm:rounded-2xl bg-gradient-to-br from-[#CCF2F4] to-[#A4EBF3] flex items-center justify-center shadow-sm">
                  <Sparkles className="w-4 h-4 sm:w-6 sm:h-6 text-slate-900" />
                </div>
                <h3 className="text-base sm:text-2xl font-bold text-slate-900 tracking-tight">
                  Pantau Pasar Forex Lebih Tenang &amp; Cepat
                </h3>
                <p className="text-xs sm:text-sm text-[#777777] leading-relaxed">
                  Tanyakan sentimen mata uang, pergerakan emas, perbandingan pair, atau jadwal
                  kalender ekonomi live.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3 max-w-2xl mx-auto">
                {QUICK_PROMPTS.map((item) => (
                  <button
                    key={item.text}
                    disabled={sending || Boolean(streamingMessageId)}
                    onClick={() => onSendMessage(item.text)}
                    className="group p-2.5 sm:p-4 rounded-xl sm:rounded-2xl bg-[#F4F9F9]/85 hover:bg-white border border-[#CCF2F4] hover:border-[#A4EBF3] hover:shadow-[0_6px_20px_rgba(164,235,243,0.28)] text-left transition-all flex sm:block items-start gap-2 sm:space-y-1.5 disabled:opacity-50"
                  >
                    <span className="inline-block px-2 py-0.5 rounded-full bg-[#CCF2F4] text-[9.5px] sm:text-[10px] font-semibold text-slate-700 shrink-0 mt-0.5 sm:mt-0">
                      {item.tag}
                    </span>
                    <div className="text-xs sm:text-[13px] text-slate-700 group-hover:text-slate-900 leading-snug">
                      {item.text}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === "user";
              return (
                <div
                  key={msg.id}
                  className={`flex gap-2.5 sm:gap-3.5 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser && (
                    <div className="hidden sm:flex w-8 h-8 rounded-xl bg-[#CCF2F4] items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-4 h-4 text-slate-900" />
                    </div>
                  )}

                  {isUser ? (
                    <div className="text-[13.5px] sm:text-[14px] max-w-[88%] sm:max-w-xl rounded-2xl rounded-tr-md px-3.5 py-2.5 sm:px-4 sm:py-3 bg-[#CCF2F4] text-slate-900 shadow-sm">
                      <div className="space-y-1">{renderFormattedText(msg.content)}</div>
                    </div>
                  ) : (
                    <StreamingAssistantBubble
                      msg={msg}
                      isStreaming={msg.id === streamingMessageId}
                      onStreamingComplete={onStreamingComplete}
                      onScrollTick={() => endRef.current?.scrollIntoView({ behavior: "auto" })}
                    />
                  )}

                  {isUser && (
                    <div className="hidden sm:flex w-8 h-8 rounded-xl bg-[#F4F9F9] border border-[#CCF2F4] items-center justify-center shrink-0 mt-0.5">
                      <User className="w-4 h-4 text-slate-600" />
                    </div>
                  )}
                </div>
              );
            })
          )}

          {sending && (
            <div className="flex gap-2.5 sm:gap-3.5">
              <div className="hidden sm:flex w-8 h-8 rounded-xl bg-[#CCF2F4] items-center justify-center shrink-0">
                <Bot className="w-4 h-4 text-slate-900 animate-pulse" />
              </div>
              <div className="px-3.5 py-2.5 sm:px-4 sm:py-3 rounded-2xl rounded-tl-md bg-[#F4F9F9] border border-[#CCF2F4] text-xs text-slate-600 flex items-center gap-2.5 shadow-sm">
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3] animate-bounce [animation-delay:-0.2s]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3] animate-bounce [animation-delay:-0.1s]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-[#A4EBF3] animate-bounce" />
                </span>
                <span className="font-medium text-slate-700">
                  {thinkingHint || "Menelusuri berita keuangan & kalender ekonomi terbaru..."}
                </span>
              </div>
            </div>
          )}

          <div ref={endRef} />
        </div>
      </div>

      {/* Floating Minimalist Input Composer */}
      <div className="shrink-0 px-3 sm:px-6 pb-2.5 sm:pb-5 pt-1.5 sm:pt-2 bg-gradient-to-t from-white via-white to-white/0">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
          <div className="flex items-center gap-1.5 sm:gap-2 bg-[#F4F9F9] border border-[#CCF2F4] focus-within:border-[#A4EBF3] focus-within:bg-white focus-within:shadow-[0_4px_20px_rgba(164,235,243,0.3)] rounded-full sm:rounded-2xl pl-3.5 sm:pl-4 pr-1.5 sm:pr-2 py-1 sm:py-2 transition-all">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Tanya sentimen, berita, atau jadwal..."
              className="flex-1 min-w-0 bg-transparent text-[13px] sm:text-sm text-slate-800 placeholder:text-[#AAAAAA] focus:outline-none py-1"
              disabled={sending}
            />
            <button
              type="submit"
              disabled={!input.trim() || sending || Boolean(streamingMessageId)}
              className="w-8 h-8 sm:w-9 sm:h-9 rounded-full sm:rounded-xl bg-[#A4EBF3] hover:bg-[#8de2ec] disabled:opacity-40 text-slate-900 flex items-center justify-center transition-all shadow-sm shrink-0"
              title="Kirim pertanyaan"
            >
              <ArrowUp className="w-4 h-4 stroke-[2.5]" />
            </button>
          </div>
          <p className="hidden sm:block mt-2 text-[11px] text-[#AAAAAA] text-center">
            Disusun otomatis dari berita keuangan &amp; kalender ekonomi live · Bukan nasihat investasi.
          </p>
        </form>
      </div>
    </div>
  );
}
