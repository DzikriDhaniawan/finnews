const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }

  return res.json();
}

export const api = {
  getHealth: () => request("/api/health"),

  // Chatbot RAG
  sendChat: ({ message, session_id, currency_filter, history = [] }) =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        session_id: session_id || null,
        currency_filter: currency_filter && currency_filter !== "ALL" ? currency_filter : null,
        history,
      }),
    }),
  getChatSessions: () => request("/api/chat/sessions"),
  getSessionMessages: (sessionId) => request(`/api/chat/sessions/${sessionId}/messages`),
  deleteChatSession: (sessionId) =>
    request(`/api/chat/sessions/${sessionId}`, { method: "DELETE" }),

  // Berita & Sinkronisasi
  getNews: ({ currency, sentiment, q, limit = 60 } = {}) => {
    const params = new URLSearchParams();
    if (currency && currency !== "ALL") params.set("currency", currency);
    if (sentiment && sentiment !== "all") params.set("sentiment", sentiment);
    if (q) params.set("q", q);
    if (limit) params.set("limit", String(limit));
    return request(`/api/news?${params.toString()}`);
  },
  syncData: () => request("/api/news/sync", { method: "POST" }),

  // Kalender Ekonomi
  getCalendar: ({ country, impact, limit = 200 } = {}) => {
    const params = new URLSearchParams();
    if (country && country !== "ALL") params.set("country", country);
    if (impact && impact !== "all") params.set("impact", impact);
    if (limit) params.set("limit", String(limit));
    return request(`/api/calendar?${params.toString()}`);
  },

  // Analisis Pasar & Ringkasan Harian
  getAnalytics: (currency) => {
    const query = currency && currency !== "ALL" ? `?currency=${encodeURIComponent(currency)}` : "";
    return request(`/api/analytics/overview${query}`);
  },
  getDailyBriefing: () => request("/api/briefing/daily"),
  generateDailyBriefing: () => request("/api/briefing/generate", { method: "POST" }),
  getBriefingHistory: () => request("/api/briefing/history"),
};
