import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.database import db_cursor, parse_json_field
from app.services.rag_synthesizer import synthesize_pure_rag_response
from app.services.retriever import retrieve_rag_context


def _serialize_message(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "role": row["role"],
        "content": row["content"],
        "citations": parse_json_field(row["citations"], []),
        "rag_context": parse_json_field(row["rag_context"], {}),
        "llm_status": row["llm_status"],
        "created_at": row["created_at"],
    }


def list_sessions() -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.title, s.created_at, s.updated_at,
                   COUNT(m.id) AS message_count
            FROM chat_sessions s
            LEFT JOIN chat_messages m ON m.session_id = s.id
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            LIMIT 30
            """
        )
        return [dict(r) for r in cur.fetchall()]


def get_session_messages(session_id: str) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, session_id, role, content, citations, rag_context, llm_status, created_at
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        )
        return [_serialize_message(dict(r)) for r in cur.fetchall()]


def delete_session(session_id: str) -> bool:
    with db_cursor() as cur:
        cur.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0


def _estimate_query_complexity(message: str, retrieval: dict[str, Any]) -> tuple[str, int]:
    """Menghitung tingkat kompleksitas pertanyaan untuk delay berpikir yang natural."""
    style = retrieval.get("question_style", "general_qa")
    words = len(message.strip().split())
    currencies = len(retrieval.get("explicit_currencies") or [])
    total_docs = int(retrieval.get("news_count", 0)) + int(retrieval.get("events_count", 0))

    if style in ("greeting", "out_of_domain"):
        return "simple", 500

    score = 0
    if style in ("comparison", "cause_analysis"):
        score += 3
    elif style in ("sentiment_outlook", "general_qa"):
        score += 2
    else:
        score += 1

    if words >= 14:
        score += 2
    elif words >= 8:
        score += 1

    if currencies >= 2:
        score += 2
    elif currencies == 1:
        score += 1

    if total_docs >= 6:
        score += 2
    elif total_docs >= 3:
        score += 1

    if score <= 3:
        return "simple", min(1150, 750 + words * 25 + total_docs * 45)
    if score <= 6:
        return "medium", min(1950, 1250 + words * 30 + total_docs * 55)
    return "complex", min(2900, 1950 + words * 35 + total_docs * 65)


async def handle_chat_query(
    message: str,
    session_id: str | None = None,
    currency_filter: str | None = None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    active_session_id = session_id or f"sess_{uuid.uuid4().hex[:12]}"
    session_title = (message.strip()[:56] + "...") if len(message.strip()) > 56 else message.strip()

    # Jika client tidak mengirim history (misal via Swagger lokal), ambil dari SQLite lokal
    effective_history = history or (
        get_session_messages(active_session_id)[-6:]
        if (session_id and not settings.is_serverless)
        else []
    )

    # 1. Tahap Retrieval (Multi-turn Context-Aware Hybrid Pure RAG)
    retrieval = retrieve_rag_context(
        query=message,
        currency_filter=currency_filter,
        history=effective_history,
    )

    # 2. Tahap Sintesis Pure RAG (tanpa LLM eksternal — bahasa natural & kontekstual)
    synthesis = synthesize_pure_rag_response(
        user_query=message,
        retrieval=retrieval,
    )

    complexity_level, thinking_ms = _estimate_query_complexity(message, retrieval)

    rag_debug_payload = {
        "intent": retrieval["intent"],
        "question_style": retrieval.get("question_style", "general_qa"),
        "complexity_level": complexity_level,
        "thinking_ms": thinking_ms,
        "detected_currencies": retrieval["detected_currencies"],
        "explicit_currencies": retrieval.get("explicit_currencies", []),
        "primary_event_title": retrieval.get("primary_event_title"),
        "primary_event_country": retrieval.get("primary_event_country"),
        "carried_context": retrieval.get("carried_context", {}),
        "search_terms": retrieval["search_terms"],
        "news_count": retrieval["news_count"],
        "events_count": retrieval["events_count"],
        "prepared_prompt": synthesis.pipeline_summary,
    }

    reply_time = datetime.now(timezone.utc).isoformat()

    # Di mode Vercel Serverless, tidak perlu menyimpan obrolan user ke /tmp bersama (100% privat di device user)
    if settings.is_serverless:
        base_id = int(datetime.now(timezone.utc).timestamp() * 1000)
        user_msg = {
            "id": base_id,
            "session_id": active_session_id,
            "role": "user",
            "content": message.strip(),
            "citations": [],
            "rag_context": {},
            "llm_status": "user",
            "created_at": now_iso,
        }
        assistant_msg = {
            "id": base_id + 1,
            "session_id": active_session_id,
            "role": "assistant",
            "content": synthesis.text,
            "citations": retrieval["citations"],
            "rag_context": rag_debug_payload,
            "llm_status": synthesis.engine,
            "created_at": reply_time,
        }
        return {
            "session_id": active_session_id,
            "user_message": user_msg,
            "assistant_message": assistant_msg,
            "llm_configured": True,
            "llm_provider": "pure-rag",
        }

    with db_cursor() as cur:
        cur.execute("SELECT id FROM chat_sessions WHERE id = ?", (active_session_id,))
        if not cur.fetchone():
            cur.execute(
                """
                INSERT INTO chat_sessions (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (active_session_id, session_title, now_iso, now_iso),
            )
        else:
            cur.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now_iso, active_session_id),
            )

        cur.execute(
            """
            INSERT INTO chat_messages (session_id, role, content, citations, rag_context, llm_status, created_at)
            VALUES (?, 'user', ?, '[]', '{}', 'user', ?)
            """,
            (active_session_id, message.strip(), now_iso),
        )
        user_msg_id = cur.lastrowid

        cur.execute(
            """
            INSERT INTO chat_messages (session_id, role, content, citations, rag_context, llm_status, created_at)
            VALUES (?, 'assistant', ?, ?, ?, ?, ?)
            """,
            (
                active_session_id,
                synthesis.text,
                json.dumps(retrieval["citations"]),
                json.dumps(rag_debug_payload),
                synthesis.engine,
                reply_time,
            ),
        )
        assistant_msg_id = cur.lastrowid
        cur.execute(
            "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
            (reply_time, active_session_id),
        )

        cur.execute("SELECT * FROM chat_messages WHERE id = ?", (user_msg_id,))
        user_msg = _serialize_message(dict(cur.fetchone()))

        cur.execute("SELECT * FROM chat_messages WHERE id = ?", (assistant_msg_id,))
        assistant_msg = _serialize_message(dict(cur.fetchone()))

    return {
        "session_id": active_session_id,
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "llm_configured": True,
        "llm_provider": "pure-rag",
    }
