"""Sorgu geçmişi: çalıştırılan sorguları veritabanında saklar."""
import database

HISTORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS panel_gecmis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sql TEXT NOT NULL,
    basarili INTEGER NOT NULL,
    satir_sayisi INTEGER,
    sure_ms REAL,
    kaynak TEXT DEFAULT 'editor',
    tarih TEXT DEFAULT (datetime('now', 'localtime'))
);
"""


def init_history(db_path=None):
    conn = database.get_connection(db_path)
    conn.executescript(HISTORY_SCHEMA)
    conn.commit()
    conn.close()


def add_entry(sql, result, source="editor", db_path=None):
    conn = database.get_connection(db_path)
    conn.execute(
        "INSERT INTO panel_gecmis (sql, basarili, satir_sayisi, sure_ms, kaynak) "
        "VALUES (?, ?, ?, ?, ?)",
        (sql, int(result.get("ok", False)), result.get("row_count"),
         result.get("elapsed_ms"), source),
    )
    conn.commit()
    conn.close()


def list_entries(limit=30, db_path=None):
    conn = database.get_connection(db_path)
    rows = conn.execute(
        "SELECT * FROM panel_gecmis ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear(db_path=None):
    conn = database.get_connection(db_path)
    conn.execute("DELETE FROM panel_gecmis")
    conn.commit()
    conn.close()
