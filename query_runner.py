"""SQL sorgularını çalıştırma modülü."""
import sqlite3
import time

import database
import security

MAX_ROWS = 500


def run_query(sql, read_only=True, db_path=None):
    """Sorguyu çalıştırır, sonucu sözlük olarak döndürür."""
    sql = (sql or "").strip()
    if not sql:
        return {"ok": False, "error": "Sorgu boş olamaz."}

    allowed, message = security.check(sql, read_only)
    if not allowed:
        return {"ok": False, "error": message, "blocked": True}

    conn = database.get_connection(db_path)
    start = time.perf_counter()
    try:
        if read_only:
            # İkinci güvenlik katmanı: SQLite seviyesinde yazmayı kapat
            conn.execute("PRAGMA query_only = ON")
        cur = conn.cursor()
        cur.execute(sql)
        if cur.description:  # SELECT benzeri, satır döndüren sorgu
            columns = [d[0] for d in cur.description]
            rows = cur.fetchmany(MAX_ROWS + 1)
            truncated = len(rows) > MAX_ROWS
            rows = [list(r) for r in rows[:MAX_ROWS]]
            result = {"ok": True, "columns": columns, "rows": rows,
                      "row_count": len(rows), "truncated": truncated}
        else:
            conn.commit()
            result = {"ok": True, "columns": [], "rows": [],
                      "row_count": 0, "affected": cur.rowcount,
                      "message": f"Sorgu çalıştı. Etkilenen satır: {cur.rowcount}"}
    except sqlite3.Error as e:
        result = {"ok": False, "error": f"SQL hatası: {e}"}
    finally:
        conn.close()
    if result["ok"] and security.is_dangerous(sql):
        result["warning"] = "Dikkat: Bu sorgu çok sayıda veriyi etkileyebilecek bir işlemdi."
    result["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 2)
    return result
