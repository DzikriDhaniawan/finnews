import React from "react";
import {
  Activity,
  BarChart3,
  Bot,
  CalendarDays,
  MessageSquare,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";

export const NAV_ITEMS = [
  { id: "chat", label: "Chatbot RAG", shortLabel: "Chat", icon: Bot },
  { id: "briefing", label: "Ringkasan Harian", shortLabel: "Ringkasan", icon: Sparkles },
  { id: "analytics", label: "Analisis Pasar", shortLabel: "Analisis", icon: BarChart3 },
  { id: "data", label: "Kalender & Berita", shortLabel: "Kalender", icon: CalendarDays },
];

export default function Sidebar({
  activeTab,
  onSelectTab,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  health,
  syncing,
  onSync,
  mobileOpen,
  onCloseMobile,
}) {
  const isLive = health?.last_sync?.mode === "live";
  const activeSourcesCount = health?.last_sync?.active_sources?.length || 0;

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#F4F9F9] lg:bg-[#F4F9F9]/75 select-none">
      {/* Brand Header */}
      <div className="px-4 lg:px-5 py-3.5 lg:py-5 flex items-center justify-between border-b border-[#CCF2F4]/70 lg:border-b-0">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 lg:w-8 lg:h-8 rounded-xl bg-gradient-to-br from-[#A4EBF3] to-[#CCF2F4] border border-[#A4EBF3] flex items-center justify-center shadow-sm">
            <Activity className="w-3.5 h-3.5 lg:w-4 lg:h-4 text-slate-900" />
          </div>
          <h1 className="text-[15px] lg:text-[16px] font-bold text-slate-900 tracking-tight leading-none">
            FinNews
          </h1>
        </div>

        <div className="flex items-center gap-1">
          <button
            onClick={() => {
              onNewChat();
              onSelectTab("chat");
              onCloseMobile?.();
            }}
            className="w-7 h-7 lg:w-8 lg:h-8 rounded-lg lg:rounded-xl bg-white hover:bg-[#CCF2F4] border border-[#CCF2F4] flex items-center justify-center text-slate-700 transition-colors"
            title="Percakapan Baru"
          >
            <Plus className="w-3.5 h-3.5 lg:w-4 lg:h-4" />
          </button>

          <button
            onClick={onCloseMobile}
            className="lg:hidden w-7 h-7 rounded-lg hover:bg-white flex items-center justify-center text-slate-500 transition-colors"
            title="Tutup menu"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Main Navigation — compact on mobile drawer */}
      <nav className="px-2.5 lg:px-3 pt-2.5 lg:pt-0 space-y-0.5 lg:space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onSelectTab(item.id);
                onCloseMobile?.();
              }}
              className={`w-full flex items-center gap-2.5 lg:gap-3 px-2.5 lg:px-3 py-2 lg:py-2.5 rounded-xl text-left text-xs lg:text-[13px] transition-all ${
                isActive
                  ? "bg-white text-slate-900 font-semibold border border-[#A4EBF3] shadow-[0_2px_8px_rgba(164,235,243,0.3)]"
                  : "text-slate-600 hover:bg-white/70 hover:text-slate-900 border border-transparent font-medium"
              }`}
            >
              <span
                className={`w-6 h-6 lg:w-7 lg:h-7 rounded-lg flex items-center justify-center transition-colors ${
                  isActive ? "bg-[#CCF2F4] text-slate-900" : "bg-transparent text-[#888888]"
                }`}
              >
                <Icon className="w-3.5 h-3.5 lg:w-4 lg:h-4" />
              </span>
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Chat Sessions List */}
      <div className="flex-1 min-h-0 flex flex-col mt-4 pt-4 border-t border-[#CCF2F4]/80">
        <div className="px-5 mb-2 flex items-center justify-between">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-[#999999]">
            Riwayat Diskusi
          </span>
          {sessions.length > 0 && (
            <span className="text-[10px] font-mono text-[#AAAAAA]">{sessions.length}</span>
          )}
        </div>

        <div className="flex-1 overflow-y-auto px-3 pb-3 space-y-0.5">
          {sessions.length === 0 ? (
            <div className="mx-1 px-3 py-5 text-[11px] text-[#999999] text-center bg-white/60 border border-dashed border-[#CCF2F4] rounded-xl leading-relaxed">
              Belum ada percakapan. Mulai tanyakan berita forex atau jadwal ekonomi.
            </div>
          ) : (
            sessions.map((sess) => {
              const selected = activeTab === "chat" && activeSessionId === sess.id;
              return (
                <div
                  key={sess.id}
                  onClick={() => {
                    onSelectSession(sess.id);
                    onSelectTab("chat");
                    onCloseMobile?.();
                  }}
                  className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl cursor-pointer transition-all ${
                    selected
                      ? "bg-[#CCF2F4]/70 text-slate-900 font-medium"
                      : "text-slate-600 hover:bg-white/80 hover:text-slate-900"
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 text-[#AAAAAA]" />
                    <span className="text-xs truncate">{sess.title}</span>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteSession(sess.id);
                    }}
                    className="lg:opacity-0 lg:group-hover:opacity-100 text-[#AAAAAA] hover:text-rose-500 transition-all p-1 rounded-md hover:bg-white"
                    title="Hapus percakapan"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Minimalist Footer */}
      <div className="p-3 border-t border-[#CCF2F4]/80 bg-white/80 space-y-2">
        <button
          onClick={onSync}
          disabled={syncing}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-[#A4EBF3] hover:bg-[#8ee2ec] text-xs font-semibold text-slate-900 transition-all disabled:opacity-60 shadow-sm"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
          {syncing ? "Menyinkronkan..." : "Perbarui Data Live"}
        </button>

        <div className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-[#F4F9F9] border border-[#CCF2F4]/80 text-[11px]">
          <div className="flex items-center gap-1.5 text-slate-700 font-medium">
            <span
              className={`w-2 h-2 rounded-full ${
                isLive ? "bg-emerald-500 animate-pulse" : "bg-[#A4EBF3]"
              }`}
            />
            <span>{isLive ? `Live · ${activeSourcesCount} sumber` : "Mode Lokal"}</span>
          </div>
          <span className="font-mono text-[10px] text-[#888888]">
            {health?.auto_sync_interval_minutes || 15}m
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Static Sidebar */}
      <aside className="hidden lg:flex w-64 shrink-0 border-r border-[#CCF2F4] h-full flex-col">
        {sidebarContent}
      </aside>

      {/* Mobile Slide-Over Drawer */}
      <div
        className={`lg:hidden fixed inset-0 z-50 transition-opacity duration-200 ${
          mobileOpen ? "opacity-100 pointer-events-auto" : "opacity-0 pointer-events-none"
        }`}
      >
        <div
          className="absolute inset-0 bg-slate-900/25 backdrop-blur-[2px]"
          onClick={onCloseMobile}
        />
        <aside
          className={`absolute inset-y-0 left-0 w-64 max-w-[80vw] border-r border-[#CCF2F4] shadow-2xl transform transition-transform duration-200 ease-out ${
            mobileOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {sidebarContent}
        </aside>
      </div>
    </>
  );
}
