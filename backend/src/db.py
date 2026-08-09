import sqlite3
import json
import threading
from datetime import datetime

DB_PATH = "./caller_data.db"
_lock = threading.Lock()


def init_db():
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS callers (
                    user_id TEXT PRIMARY KEY,
                    name TEXT,
                    language_preference TEXT,
                    facts TEXT,
                    last_interaction TEXT
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def get_caller(user_id: str):
    if not user_id:
        return None
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute("SELECT user_id, name, language_preference, facts, last_interaction FROM callers WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if not row:
                return None
            facts = json.loads(row[3]) if row[3] else {}
            return {
                "user_id": row[0],
                "name": row[1],
                "language_preference": row[2],
                "facts": facts,
                "last_interaction": row[4],
            }
        finally:
            conn.close()


def find_caller_by_name(name: str):
    if not name:
        return None
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute("SELECT user_id, name, language_preference, facts, last_interaction FROM callers WHERE LOWER(name) = LOWER(?) LIMIT 1", (name,))
            row = cur.fetchone()
            if not row:
                return None
            facts = json.loads(row[3]) if row[3] else {}
            return {
                "user_id": row[0],
                "name": row[1],
                "language_preference": row[2],
                "facts": facts,
                "last_interaction": row[4],
            }
        finally:
            conn.close()


def save_caller(record: dict):
    # record should contain user_id and name at minimum
    user_id = record.get("user_id")
    if not user_id:
        raise ValueError("user_id is required")

    name = record.get("name")
    language_preference = record.get("language_preference")
    facts = record.get("facts") or {}
    last_interaction = record.get("last_interaction") or datetime.utcnow().isoformat()

    facts_json = json.dumps(facts)

    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO callers (user_id, name, language_preference, facts, last_interaction)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                  name=excluded.name,
                  language_preference=excluded.language_preference,
                  facts=excluded.facts,
                  last_interaction=excluded.last_interaction
                """,
                (user_id, name, language_preference, facts_json, last_interaction),
            )
            conn.commit()
        finally:
            conn.close()

    return get_caller(user_id)
