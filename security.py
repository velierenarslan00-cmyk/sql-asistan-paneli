"""Sorgu güvenliği: tehlikeli / veri değiştiren sorguları tespit eder."""
import re

YAZMA_KOMUTLARI = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
                   "REPLACE", "TRUNCATE", "ATTACH", "DETACH", "VACUUM", "REINDEX")
TEHLIKELI_KOMUTLAR = ("DROP", "TRUNCATE", "ALTER", "ATTACH", "DETACH")


def _strip_comments(sql):
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return sql


def first_keyword(sql):
    m = re.match(r"\s*(\w+)", _strip_comments(sql))
    return m.group(1).upper() if m else ""


def is_write_query(sql):
    kw = first_keyword(sql)
    if kw == "WITH":  # CTE ile başlayan yazma sorguları
        body = _strip_comments(sql).upper()
        return any(re.search(rf"\b{k}\b", body) for k in ("INSERT", "UPDATE", "DELETE"))
    return kw in YAZMA_KOMUTLARI


def is_dangerous(sql):
    return first_keyword(sql) in TEHLIKELI_KOMUTLAR or (
        first_keyword(sql) in ("DELETE", "UPDATE")
        and not re.search(r"\bWHERE\b", sql, re.IGNORECASE)
    )


def check(sql, read_only=True):
    """(izin_var_mi, mesaj) döndürür."""
    if read_only and is_write_query(sql):
        return False, ("Salt-okunur mod açık: veri değiştiren sorgular "
                       f"({first_keyword(sql)}) engellendi. Panelden modu kapatabilirsiniz.")
    return True, ""
