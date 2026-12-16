import json
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from app.config import settings


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.resolved_db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_cursor() -> Iterator[sqlite3.Cursor]:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS news_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                url TEXT NOT NULL,
                published_at TEXT NOT NULL,
                currencies TEXT NOT NULL DEFAULT '[]',
                sentiment_label TEXT NOT NULL DEFAULT 'neutral',
                sentiment_score REAL NOT NULL DEFAULT 0.0,
                keywords TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        # Full-text search index (FTS5) untuk retrieval cepat dan ringan secara lokal
        cur.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS news_fts USING fts5(
                title,
                summary,
                content,
                currencies,
                keywords,
                content='news_articles',
                content_rowid='id'
            );
            """
        )

        cur.execute(
            """
            CREATE TRIGGER IF NOT EXISTS news_ai AFTER INSERT ON news_articles BEGIN
                INSERT INTO news_fts(rowid, title, summary, content, currencies, keywords)
                VALUES (new.id, new.title, new.summary, new.content, new.currencies, new.keywords);
            END;
            """
        )
        cur.execute(
            """
            CREATE TRIGGER IF NOT EXISTS news_ad AFTER DELETE ON news_articles BEGIN
                INSERT INTO news_fts(news_fts, rowid, title, summary, content, currencies, keywords)
                VALUES ('delete', old.id, old.title, old.summary, old.content, old.currencies, old.keywords);
            END;
            """
        )
        cur.execute(
            """
            CREATE TRIGGER IF NOT EXISTS news_au AFTER UPDATE ON news_articles BEGIN
                INSERT INTO news_fts(news_fts, rowid, title, summary, content, currencies, keywords)
                VALUES ('delete', old.id, old.title, old.summary, old.content, old.currencies, old.keywords);
                INSERT INTO news_fts(rowid, title, summary, content, currencies, keywords)
                VALUES (new.id, new.title, new.summary, new.content, new.currencies, new.keywords);
            END;
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS economic_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                title TEXT NOT NULL,
                country TEXT NOT NULL,
                event_date TEXT NOT NULL,
                impact TEXT NOT NULL DEFAULT 'Medium',
                forecast TEXT DEFAULT '',
                previous TEXT DEFAULT '',
                actual TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_briefings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                briefing_date TEXT UNIQUE NOT NULL,
                market_mood TEXT NOT NULL,
                headline TEXT NOT NULL,
                executive_summary TEXT NOT NULL,
                key_highlights TEXT NOT NULL DEFAULT '[]',
                high_impact_events TEXT NOT NULL DEFAULT '[]',
                currency_outlooks TEXT NOT NULL DEFAULT '[]',
                sources_count INTEGER NOT NULL DEFAULT 0,
                generated_by TEXT NOT NULL DEFAULT 'rule-based-placeholder',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                citations TEXT NOT NULL DEFAULT '[]',
                rag_context TEXT NOT NULL DEFAULT '{}',
                llm_status TEXT NOT NULL DEFAULT 'placeholder',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );
            """
        )

        cur.execute("CREATE INDEX IF NOT EXISTS idx_news_published ON news_articles(published_at DESC);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_events_date ON economic_events(event_date ASC);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON chat_messages(session_id, id ASC);")


def parse_json_field(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default
