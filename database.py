"""Veritabanı işlemleri: bağlantı, örnek veri ve şema bilgisi."""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SQL_PANEL_DB", os.path.join(BASE_DIR, "ornek.db"))


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


ORNEK_SEMA = """
CREATE TABLE IF NOT EXISTS bolumler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ogrenciler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    soyad TEXT NOT NULL,
    sehir TEXT,
    bolum_id INTEGER REFERENCES bolumler(id),
    kayit_yili INTEGER
);
CREATE TABLE IF NOT EXISTS dersler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    kredi INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS notlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ogrenci_id INTEGER REFERENCES ogrenciler(id),
    ders_id INTEGER REFERENCES dersler(id),
    puan INTEGER CHECK (puan BETWEEN 0 AND 100)
);
"""

BOLUMLER = ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği", "Elektrik-Elektronik"]
OGRENCILER = [
    ("Ali", "Yılmaz", "İstanbul", 1, 2022),
    ("Ayşe", "Demir", "Ankara", 1, 2023),
    ("Mehmet", "Kaya", "İzmir", 2, 2022),
    ("Zeynep", "Çelik", "İstanbul", 2, 2024),
    ("Can", "Şahin", "Bursa", 3, 2023),
    ("Elif", "Arslan", "Ankara", 1, 2024),
    ("Burak", "Koç", "İstanbul", 3, 2022),
    ("Selin", "Aydın", "İzmir", 2, 2023),
]
DERSLER = [
    ("Veritabanı Sistemleri", 4),
    ("Yapay Zeka ile Programlama", 3),
    ("Algoritmalar", 4),
    ("Web Programlama", 3),
]
NOTLAR = [
    (1, 1, 85), (1, 2, 90), (1, 3, 70),
    (2, 1, 95), (2, 2, 88), (2, 4, 76),
    (3, 1, 60), (3, 3, 55), (3, 4, 80),
    (4, 2, 92), (4, 4, 98),
    (5, 1, 45), (5, 3, 65),
    (6, 1, 78), (6, 2, 84), (6, 3, 91),
    (7, 2, 70), (7, 4, 66),
    (8, 1, 88), (8, 3, 79), (8, 4, 85),
]


def init_db(db_path=None):
    """Örnek veritabanını oluşturur (tablolar boşsa veri ekler)."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.executescript(ORNEK_SEMA)
    if cur.execute("SELECT COUNT(*) FROM bolumler").fetchone()[0] == 0:
        cur.executemany("INSERT INTO bolumler (ad) VALUES (?)", [(b,) for b in BOLUMLER])
        cur.executemany(
            "INSERT INTO ogrenciler (ad, soyad, sehir, bolum_id, kayit_yili) VALUES (?,?,?,?,?)",
            OGRENCILER,
        )
        cur.executemany("INSERT INTO dersler (ad, kredi) VALUES (?,?)", DERSLER)
        cur.executemany(
            "INSERT INTO notlar (ogrenci_id, ders_id, puan) VALUES (?,?,?)", NOTLAR
        )
    conn.commit()
    conn.close()


def get_schema(db_path=None):
    """Tabloları, sütunlarını ve satır sayılarını döndürür."""
    conn = get_connection(db_path)
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'panel_%' ORDER BY name"
    ).fetchall()
    schema = []
    for t in tables:
        name = t["name"]
        cols = conn.execute(f'PRAGMA table_info("{name}")').fetchall()
        count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        schema.append({
            "name": name,
            "row_count": count,
            "columns": [
                {"name": c["name"], "type": c["type"], "pk": bool(c["pk"]),
                 "notnull": bool(c["notnull"])}
                for c in cols
            ],
        })
    conn.close()
    return schema


def schema_as_text(db_path=None):
    """Şemayı yapay zekaya verilecek düz metin haline getirir."""
    lines = []
    for t in get_schema(db_path):
        cols = ", ".join(f"{c['name']} {c['type']}" for c in t["columns"])
        lines.append(f"{t['name']}({cols})")
    return "\n".join(lines)
