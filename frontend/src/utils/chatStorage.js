const STORAGE_KEY = "finnews_chat_sessions_v1";
const MAX_SESSIONS = 30;
const MAX_MESSAGES_PER_SESSION = 60;

export function loadLocalSessions() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((s) => s && typeof s.id === "string" && Array.isArray(s.messages))
      .sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
  } catch {
    return [];
  }
}

export function saveLocalSessions(sessions) {
  const trimmed = (sessions || []).slice(0, MAX_SESSIONS).map((sess) => ({
    ...sess,
    messages: (sess.messages || []).slice(-MAX_MESSAGES_PER_SESSION),
  }));

  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // Jika kuota localStorage penuh, pangkas teks debug prepared_prompt pada sesi lama
    try {
      const compact = trimmed.slice(0, 15).map((sess) => ({
        ...sess,
        messages: sess.messages.map((m) => ({
          ...m,
          rag_context: m.rag_context
            ? {
                intent: m.rag_context.intent,
                question_style: m.rag_context.question_style,
                complexity_level: m.rag_context.complexity_level,
                detected_currencies: m.rag_context.detected_currencies,
                news_count: m.rag_context.news_count,
                events_count: m.rag_context.events_count,
              }
            : {},
        })),
      }));
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(compact));
    } catch {
      // Abaikan jika browser memblokir localStorage (misal mode private ketat)
    }
  }
}

export function upsertLocalChatTurn(
  sessions,
  { sessionId, firstMessageText, userMessage, assistantMessage }
) {
  const nowIso = assistantMessage?.created_at || new Date().toISOString();
  const cleanTitle =
    firstMessageText.trim().length > 56
      ? `${firstMessageText.trim().slice(0, 56)}...`
      : firstMessageText.trim();

  const existing = sessions.find((s) => s.id === sessionId);
  let nextSessions;

  if (existing) {
    const updated = {
      ...existing,
      updated_at: nowIso,
      messages: [...(existing.messages || []), userMessage, assistantMessage],
    };
    nextSessions = [updated, ...sessions.filter((s) => s.id !== sessionId)];
  } else {
    const created = {
      id: sessionId,
      title: cleanTitle || "Percakapan Baru",
      created_at: userMessage?.created_at || nowIso,
      updated_at: nowIso,
      messages: [userMessage, assistantMessage],
    };
    nextSessions = [created, ...sessions];
  }

  saveLocalSessions(nextSessions);
  return nextSessions;
}

export function removeLocalSession(sessions, sessionId) {
  const nextSessions = sessions.filter((s) => s.id !== sessionId);
  saveLocalSessions(nextSessions);
  return nextSessions;
}
