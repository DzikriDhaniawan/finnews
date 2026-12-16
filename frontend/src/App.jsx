import React, { useCallback, useEffect, useRef, useState } from "react";
import { Activity, Menu, Plus, RefreshCw } from "lucide-react";
import { api } from "./api/client";
import {
  loadLocalSessions,
  removeLocalSession,
  upsertLocalChatTurn,
} from "./utils/chatStorage";
import Sidebar, { NAV_ITEMS } from "./components/Sidebar";
import ChatPanel from "./components/ChatPanel";
import DailyBriefingPanel from "./components/DailyBriefingPanel";
import AnalyticsPanel from "./components/AnalyticsPanel";
import DataHubPanel from "./components/DataHubPanel";

export default function App() {
  const [activeTab, setActiveTab] = useState("chat");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [toast, setToast] = useState(null);

  // Chat state (tersimpan privat per device di localStorage)
  const [sessions, setSessions] = useState(() => loadLocalSessions());
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [thinkingHint, setThinkingHint] = useState("Memahami pertanyaan Anda...");
  const [streamingMessageId, setStreamingMessageId] = useState(null);
  const [chatCurrencyFilter, setChatCurrencyFilter] = useState("ALL");

  // Daily briefing state
  const [briefing, setBriefing] = useState(null);
  const [briefingHistory, setBriefingHistory] = useState([]);
  const [briefingLoading, setBriefingLoading] = useState(false);
  const [regenerating, setRegenerating] = useState(false);

  // Analytics state
  const [analytics, setAnalytics] = useState(null);
  const [analyticsCurrency, setAnalyticsCurrency] = useState("ALL");
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const analyticsReqIdRef = useRef(0);

  // Data Hub state
  const [news, setNews] = useState([]);
  const [events, setEvents] = useState([]);
  const [dataLoading, setDataLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);

  const showToast = useCallback((message, tone = "info") => {
    setToast({ message, tone });
    setTimeout(() => setToast(null), 4500);
  }, []);

  const loadBootstrap = useCallback(async () => {
    try {
      const h = await api.getHealth();
      setHealth(h);
    } catch (err) {
      showToast(`Gagal terhubung ke backend FastAPI: ${err.message}`, "error");
    }
  }, [showToast]);

  const loadBriefing = useCallback(async () => {
    setBriefingLoading(true);
    try {
      const [latest, hist] = await Promise.all([
        api.getDailyBriefing(),
        api.getBriefingHistory(),
      ]);
      setBriefing(latest);
      setBriefingHistory(hist);
    } catch (err) {
      showToast(`Gagal memuat ringkasan harian: ${err.message}`, "error");
    } finally {
      setBriefingLoading(false);
    }
  }, [showToast]);

  const loadAnalytics = useCallback(
    async (curr = "ALL") => {
      const reqId = ++analyticsReqIdRef.current;
      setAnalyticsLoading(true);
      try {
        const res = await api.getAnalytics(curr);
        if (reqId === analyticsReqIdRef.current) {
          setAnalytics(res);
        }
      } catch (err) {
        showToast(`Gagal memuat analisis: ${err.message}`, "error");
      } finally {
        if (reqId === analyticsReqIdRef.current) {
          setAnalyticsLoading(false);
        }
      }
    },
    [showToast]
  );

  const loadDataHub = useCallback(
    async (newsFilters = {}, eventFilters = {}) => {
      setDataLoading(true);
      try {
        const [n, e] = await Promise.all([
          api.getNews(newsFilters),
          api.getCalendar(eventFilters),
        ]);
        setNews(n);
        setEvents(e);
      } catch (err) {
        showToast(`Gagal memuat berita & kalender: ${err.message}`, "error");
      } finally {
        setDataLoading(false);
      }
    },
    [showToast]
  );

  useEffect(() => {
    loadBootstrap();
    loadBriefing();
    loadAnalytics("ALL");
    loadDataHub();
  }, [loadBootstrap, loadBriefing, loadAnalytics, loadDataHub]);

  const handleSelectSession = (sessionId) => {
    setStreamingMessageId(null);
    setActiveSessionId(sessionId);
    const chosen = sessions.find((s) => s.id === sessionId);
    setMessages(chosen?.messages || []);
  };

  const handleNewChat = () => {
    setStreamingMessageId(null);
    setActiveSessionId(null);
    setMessages([]);
  };

  const handleDeleteSession = (sessionId) => {
    setSessions((prev) => removeLocalSession(prev, sessionId));
    if (activeSessionId === sessionId) {
      handleNewChat();
    }
  };

  const handleSendMessage = async (text) => {
    setSending(true);
    setStreamingMessageId(null);
    setThinkingHint("Memahami konteks pertanyaan Anda...");
    const startedAt = Date.now();

    // Siapkan 6 pesan terakhir dari sesi aktif agar backend RAG memahami konteks percakapan lanjutan
    const recentHistory = messages.slice(-6).map((m) => ({
      role: m.role,
      content: m.content,
      rag_context: m.rag_context || {},
    }));

    const optimisticUserMsg = {
      id: `tmp-${Date.now()}`,
      role: "user",
      content: text,
      citations: [],
      rag_context: {},
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      const res = await api.sendChat({
        message: text,
        session_id: activeSessionId,
        currency_filter: chatCurrencyFilter,
        history: recentHistory,
      });

      const ragCtx = res.assistant_message?.rag_context || {};
      const targetThinkingMs = Number(ragCtx.thinking_ms) || 1100;
      const complexity = ragCtx.complexity_level || "medium";
      const elapsed = Date.now() - startedAt;
      const remainingMs = Math.max(0, targetThinkingMs - elapsed);

      if (remainingMs > 0) {
        if (complexity === "complex") {
          const step1 = Math.round(remainingMs * 0.45);
          const step2 = remainingMs - step1;
          setThinkingHint("Menelusuri berita forex & agenda kalender ekonomi...");
          await new Promise((r) => setTimeout(r, step1));
          setThinkingHint("Menganalisis sentimen & merangkum korelasi pasar...");
          await new Promise((r) => setTimeout(r, step2));
        } else if (complexity === "medium") {
          setThinkingHint("Menelusuri berita keuangan & jadwal ekonomi terbaru...");
          await new Promise((r) => setTimeout(r, remainingMs));
        } else {
          await new Promise((r) => setTimeout(r, remainingMs));
        }
      }

      setActiveSessionId(res.session_id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticUserMsg.id),
        res.user_message,
        res.assistant_message,
      ]);
      setStreamingMessageId(res.assistant_message.id);

      setSessions((prev) =>
        upsertLocalChatTurn(prev, {
          sessionId: res.session_id,
          firstMessageText: text,
          userMessage: res.user_message,
          assistantMessage: res.assistant_message,
        })
      );
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
      showToast(`Gagal mengirim pesan: ${err.message}`, "error");
    } finally {
      setSending(false);
    }
  };

  const handleRegenerateBriefing = async () => {
    setRegenerating(true);
    try {
      const updated = await api.generateDailyBriefing();
      setBriefing(updated);
      const hist = await api.getBriefingHistory();
      setBriefingHistory(hist);
      showToast("Ringkasan harian berhasil diperbarui!", "success");
    } catch (err) {
      showToast(`Gagal memperbarui ringkasan: ${err.message}`, "error");
    } finally {
      setRegenerating(false);
    }
  };

  const handleSyncData = async () => {
    setSyncing(true);
    try {
      const res = await api.syncData();
      showToast(res.message, res.mode === "live" ? "success" : "info");
      await Promise.all([
        loadBootstrap(),
        loadBriefing(),
        loadAnalytics(analyticsCurrency),
        loadDataHub(),
      ]);
    } catch (err) {
      showToast(`Sinkronisasi gagal: ${err.message}`, "error");
    } finally {
      setSyncing(false);
    }
  };

  const activeNavMeta = NAV_ITEMS.find((n) => n.id === activeTab) || NAV_ITEMS[0];

  return (
    <div className="flex flex-col lg:flex-row h-[100dvh] w-screen overflow-hidden bg-white text-slate-800">
      {/* Mobile & Tablet Top App Bar — slim & clean */}
      <header className="lg:hidden shrink-0 h-12 px-3 border-b border-[#CCF2F4]/80 bg-white/95 backdrop-blur flex items-center justify-between gap-2 z-30">
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            className="w-8 h-8 rounded-lg hover:bg-[#F4F9F9] active:bg-[#CCF2F4] flex items-center justify-center text-slate-700 shrink-0 transition-colors"
            aria-label="Buka menu dan riwayat"
          >
            <Menu className="w-[18px] h-[18px]" />
          </button>

          <div className="flex items-center gap-1.5 min-w-0">
            <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-[#A4EBF3] to-[#CCF2F4] flex items-center justify-center shrink-0">
              <Activity className="w-3.5 h-3.5 text-slate-900" />
            </div>
            <span className="text-[13.5px] font-bold text-slate-900 tracking-tight shrink-0">
              FinNews
            </span>
            <span className="text-[#CCCCCC] text-xs">·</span>
            <span className="text-xs font-medium text-[#777777] truncate">
              {activeNavMeta.shortLabel}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={handleSyncData}
            disabled={syncing}
            className="w-8 h-8 rounded-lg hover:bg-[#F4F9F9] active:bg-[#CCF2F4] flex items-center justify-center text-slate-600 transition-colors disabled:opacity-50"
            title="Sinkronkan Data Live"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? "animate-spin" : ""}`} />
          </button>
          <button
            type="button"
            onClick={() => {
              handleNewChat();
              setActiveTab("chat");
            }}
            className="w-8 h-8 rounded-lg bg-[#A4EBF3] hover:bg-[#8ee2ec] text-slate-900 flex items-center justify-center transition-colors"
            title="Chat Baru"
          >
            <Plus className="w-4 h-4 stroke-[2.2]" />
          </button>
        </div>
      </header>

      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        onDeleteSession={handleDeleteSession}
        health={health}
        syncing={syncing}
        onSync={handleSyncData}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <main className="flex-1 min-w-0 min-h-0 relative bg-white overflow-hidden">
        {toast && (
          <div
            className={`fixed top-14 lg:top-4 left-4 right-4 sm:left-auto sm:right-5 z-50 sm:max-w-md px-4 py-3 rounded-xl text-xs font-medium shadow-lg border backdrop-blur ${
              toast.tone === "error"
                ? "bg-rose-50 border-rose-200 text-rose-700"
                : toast.tone === "success"
                ? "bg-[#CCF2F4] border-[#A4EBF3] text-slate-800"
                : "bg-[#F4F9F9] border-[#AAAAAA]/40 text-slate-700"
            }`}
          >
            {toast.message}
          </div>
        )}

        {activeTab === "chat" && (
          <ChatPanel
            messages={messages}
            sending={sending}
            thinkingHint={thinkingHint}
            streamingMessageId={streamingMessageId}
            onStreamingComplete={() => setStreamingMessageId(null)}
            onSendMessage={handleSendMessage}
            currencyFilter={chatCurrencyFilter}
            onChangeCurrencyFilter={setChatCurrencyFilter}
            llmConnected={Boolean(health?.llm_connected)}
          />
        )}

        {activeTab === "briefing" && (
          <DailyBriefingPanel
            briefing={briefing}
            history={briefingHistory}
            loading={briefingLoading}
            regenerating={regenerating}
            onRegenerate={handleRegenerateBriefing}
            onSelectBriefing={setBriefing}
          />
        )}

        {activeTab === "analytics" && (
          <AnalyticsPanel
            analytics={analytics}
            loading={analyticsLoading}
            selectedCurrency={analyticsCurrency}
            onSelectCurrency={(code) => {
              setAnalyticsCurrency(code);
              loadAnalytics(code);
            }}
          />
        )}

        {activeTab === "data" && (
          <DataHubPanel
            news={news}
            events={events}
            loading={dataLoading}
            syncing={syncing}
            onSync={handleSyncData}
            onFilterNews={(filters) =>
              api.getNews(filters).then(setNews).catch((e) => showToast(e.message, "error"))
            }
            onFilterEvents={(filters) =>
              api.getCalendar(filters).then(setEvents).catch((e) => showToast(e.message, "error"))
            }
          />
        )}
      </main>

      {/* Mobile Bottom Navigation Bar — sleek native app style */}
      <nav className="lg:hidden shrink-0 border-t border-[#CCF2F4]/80 bg-white/95 backdrop-blur px-2 pt-1.5 pb-1.5 grid grid-cols-4 gap-1 z-30">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(item.id)}
              className="flex flex-col items-center justify-center gap-0.5 py-0.5 transition-all"
            >
              <span
                className={`px-3.5 py-1 rounded-full transition-colors ${
                  isActive ? "bg-[#CCF2F4] text-slate-900" : "text-[#888888]"
                }`}
              >
                <Icon className="w-[17px] h-[17px]" />
              </span>
              <span
                className={`text-[10px] leading-tight ${
                  isActive ? "font-semibold text-slate-900" : "font-medium text-[#888888]"
                }`}
              >
                {item.shortLabel}
              </span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
