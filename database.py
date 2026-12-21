"""Veritabanı işlemleri: bağlantı, örnek veri ve şema bilgisi."""
import os
import random
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SQL_PANEL_DB", os.path.join(BASE_DIR, "ornek.db"))


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


ORNEK_TABLOLAR = ["notlar", "ogrenciler", "dersler", "ogretmenler", "bolumler"]

ORNEK_SEMA = """
CREATE TABLE IF NOT EXISTS bolumler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ogretmenler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ad TEXT NOT NULL,
    soyad TEXT NOT NULL,
    unvan TEXT,
    bolum_id INTEGER REFERENCES bolumler(id)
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
    kredi INTEGER NOT NULL,
    ogretmen_id INTEGER REFERENCES ogretmenler(id)
);
CREATE TABLE IF NOT EXISTS notlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ogrenci_id INTEGER REFERENCES ogrenciler(id),
    ders_id INTEGER REFERENCES dersler(id),
    puan INTEGER CHECK (puan BETWEEN 0 AND 100)
);
"""

BOLUMLER = ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği", "Elektrik-Elektronik"]
OGRETMENLER = [
    ("Ahmet", "Öztürk", "Prof. Dr.", 1),
    ("Fatma", "Yıldız", "Doç. Dr.", 2),
    ("Hasan", "Erdem", "Dr. Öğr. Üyesi", 1),
    ("Gül", "Aksoy", "Dr. Öğr. Üyesi", 3),
]
OGRENCILER = [
    ("Ali", "Yılmaz", "İstanbul", 1, 2022),
    ("Ayşe", "Demir", "Ankara", 1, 2023),
    ("Mehmet", "Kaya", "İzmir", 2, 2022),
    ("Zeynep", "Çelik", "İstanbul", 2, 2024),
    ("Can", "Şahin", "Bursa", 3, 2023),
    ("Elif", "Arslan", "Ankara", 1, 2024),
    ("Burak", "Koç", "İstanbul", 3, 2022),
    ("Selin", "Aydın", "İzmir", 2, 2023),
    ("Emre", "Doğan", "Antalya", 1, 2022),
    ("Deniz", "Kurt", "İstanbul", 2, 2023),
    ("Merve", "Özdemir", "Ankara", 3, 2024),
    ("Kerem", "Aslan", "Bursa", 1, 2023),
    ("Ece", "Polat", "İzmir", 1, 2022),
    ("Onur", "Tekin", "Antalya", 2, 2024),
    ("Sude", "Kılıç", "İstanbul", 3, 2023),
    ("Barış", "Güneş", "Ankara", 2, 2022),
    ("İrem", "Yavuz", "Eskişehir", 1, 2024),
    ("Tolga", "Bulut", "İstanbul", 1, 2023),
    ("Nazlı", "Kaplan", "İzmir", 3, 2022),
    ("Arda", "Ünal", "Eskişehir", 2, 2024),
]
DERSLER = [
    ("Veritabanı Sistemleri", 4, 1),
    ("Yapay Zeka ile Programlama", 3, 2),
    ("Algoritmalar", 4, 3),
    ("Web Programlama", 3, 2),
    ("Elektrik Devreleri", 4, 4),
    ("Matematik I", 5, 3),
]


def _ornek_notlar():
    """Her çalıştırmada aynı (deterministik) notları üretir."""
    rng = random.Random(42)
    notlar = []
    for ogr_id in range(1, len(OGRENCILER) + 1):
        dersler = rng.sample(range(1, len(DERSLER) + 1), k=rng.randint(3, 5))
        yetenek = rng.randint(45, 90)
        for ders_id in sorted(dersler):
            puan = max(10, min(100, int(rng.gauss(yetenek, 12))))
            notlar.append((ogr_id, ders_id, puan))
    return notlar


NOTLAR = _ornek_notlar()


def _table_exists(conn, name):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def reset_sample_data(db_path=None):
    """Örnek tabloları silip baştan oluşturur (sorgu geçmişine dokunmaz)."""
    conn = get_connection(db_path)
    for t in ORNEK_TABLOLAR:
        conn.execute(f'DROP TABLE IF EXISTS "{t}"')
    conn.commit()
    conn.close()
    init_db(db_path)


def init_db(db_path=None):
    """Örnek veritabanını oluşturur (tablolar boşsa veri ekler)."""
    conn = get_connection(db_path)
    # Eski sürümden kalma veritabanı varsa (öğretmen tablosu yok) yenile
    if _table_exists(conn, "bolumler") and not _table_exists(conn, "ogretmenler"):
        conn.close()
        reset_sample_data(db_path)
        return
    cur = conn.cursor()
    cur.executescript(ORNEK_SEMA)
    if cur.execute("SELECT COUNT(*) FROM bolumler").fetchone()[0] == 0:
        cur.executemany("INSERT INTO bolumler (ad) VALUES (?)", [(b,) for b in BOLUMLER])
        cur.executemany(
            "INSERT INTO ogretmenler (ad, soyad, unvan, bolum_id) VALUES (?,?,?,?)",
            OGRETMENLER,
        )
        cur.executemany(
            "INSERT INTO ogrenciler (ad, soyad, sehir, bolum_id, kayit_yili) VALUES (?,?,?,?,?)",
            OGRENCILER,
        )
        cur.executemany(
            "INSERT INTO dersler (ad, kredi, ogretmen_id) VALUES (?,?,?)", DERSLER
        )
        cur.executemany(
            "INSERT INTO notlar (ogrenci_id, ders_id, puan) VALUES (?,?,?)", NOTLAR
        )
    conn.commit()
    conn.close()


def get_schema(db_path=None):
    """Tabloları, sütunlarını, ilişkilerini ve satır sayılarını döndürür."""
    conn = get_connection(db_path)
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'panel_%' ORDER BY name"
    ).fetchall()
    schema = []
    for t in tables:
        name = t["name"]
        cols = conn.execute(f'PRAGMA table_info("{name}")').fetchall()
        fks = {fk["from"]: f'{fk["table"]}.{fk["to"]}'
               for fk in conn.execute(f'PRAGMA foreign_key_list("{name}")').fetchall()}
        count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        schema.append({
            "name": name,
            "row_count": count,
            "columns": [
                {"name": c["name"], "type": c["type"], "pk": bool(c["pk"]),
                 "notnull": bool(c["notnull"]), "fk": fks.get(c["name"])}
                for c in cols
            ],
        })
    conn.close()
    return schema


def schema_as_text(db_path=None):
    """Şemayı yapay zekaya verilecek düz metin haline getirir."""
    lines = []
    for t in get_schema(db_path):
        cols = ", ".join(
            f"{c['name']} {c['type']}" + (f" -> {c['fk']}" if c["fk"] else "")
            for c in t["columns"]
        )
        lines.append(f"{t['name']}({cols})")
    return "\n".join(lines)
