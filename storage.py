import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

DB_PATH = Path("data") / "bot.db"


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                mode TEXT NOT NULL DEFAULT 'light',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                description TEXT,
                payload TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                title TEXT NOT NULL,
                probability REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                event TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.commit()


def _now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def upsert_user(chat_id: int, username: Optional[str]) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO users (chat_id, username, mode, created_at)
            VALUES (?, ?, 'light', ?)
            ON CONFLICT(chat_id) DO UPDATE SET username=excluded.username
            """,
            (chat_id, username, _now()),
        )
        conn.commit()


def set_mode(chat_id: int, mode: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE users SET mode=? WHERE chat_id=?", (mode, chat_id))
        conn.commit()


def get_mode(chat_id: int) -> str:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT mode FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    return row[0] if row else "light"


def get_user_id(chat_id: int) -> Optional[int]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT id FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    return row[0] if row else None


def save_query(chat_id: int, description: str, payload: str) -> None:
    user_id = get_user_id(chat_id)
    if user_id is None:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO queries (user_id, description, payload, created_at) VALUES (?, ?, ?, ?)",
            (user_id, description, payload, _now()),
        )
        conn.commit()


def save_history(chat_id: int, code: str, title: str, probability: float) -> None:
    user_id = get_user_id(chat_id)
    if user_id is None:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO history (user_id, code, title, probability, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, code, title, probability, _now()),
        )
        conn.commit()


def list_history(chat_id: int, limit: int = 10) -> Iterable[tuple[str, str, float, str]]:
    user_id = get_user_id(chat_id)
    if user_id is None:
        return []
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT code, title, probability, created_at
            FROM history
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return rows


def log_event(chat_id: Optional[int], event: str) -> None:
    user_id = get_user_id(chat_id) if chat_id is not None else None
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO logs (user_id, event, created_at) VALUES (?, ?, ?)",
            (user_id, event, _now()),
        )
        conn.commit()
