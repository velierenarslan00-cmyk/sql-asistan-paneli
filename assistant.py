"""Yapay zeka SQL asistanı.

İki çalışma modu vardır:
1. Claude API (anthropic paketi kurulu ve kimlik bilgisi tanımlıysa):
   doğal dili SQL'e çevirir, sorgu açıklar, hatalı sorguyu düzeltir.
2. Çevrimdışı mod (API yoksa): Türkçe anahtar kelimelere dayalı basit
   kural tabanlı çeviri ve açıklama. Böylece panel internetsiz de çalışır.
"""
import re

import database

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """Sen bir SQLite uzmanı olan SQL asistanısın. Kullanıcı Türkçe konuşur.
Veritabanı şeması:
{schema}

Kurallar:
- Sadece yukarıdaki tablo ve sütunları kullan.
- SQL istendiğinde SADECE tek bir SQLite sorgusu döndür; açıklama, markdown veya ``` kullanma.
- Açıklama istendiğinde kısa ve anlaşılır Türkçe yaz."""


# --------------------------------------------------------------------------
# Claude API modu
# --------------------------------------------------------------------------
def _get_client():
    try:
        import anthropic
        return anthropic.Anthropic()
    except Exception:  # paket yok ya da kimlik bilgisi yok
        return None


def _ask_claude(task_prompt):
    """Claude'a soru sorar; başarısız olursa None döndürür."""
    client = _get_client()
    if client is None:
        return None
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=SYSTEM_PROMPT.format(schema=database.schema_as_text()),
            messages=[{"role": "user", "content": task_prompt}],
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except Exception as e:  # ağ hatası, yetki hatası vb.
        print(f"[asistan] Claude API kullanılamadı: {e}")
        return None
    if response.stop_reason == "refusal":
        return None
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return text or None


def _clean_sql(text):
    text = re.sub(r"^```(?:sql)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    return text.strip()


# --------------------------------------------------------------------------
# Çevrimdışı (kural tabanlı) mod
# --------------------------------------------------------------------------
TABLO_ANAHTARLARI = {
    "ogrenciler": ["öğrenci", "ogrenci"],
    "dersler": ["ders"],
    "notlar": ["not", "puan"],
    "bolumler": ["bölüm", "bolum"],
}
SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Bursa"]


def _tr_lower(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def offline_text_to_sql(question):
    q = _tr_lower(question)

    # Özel kalıplar
    if "ortalama" in q and ("öğrenci" in q or "ogrenci" in q):
        return ("SELECT o.ad, o.soyad, ROUND(AVG(n.puan), 1) AS ortalama\n"
                "FROM ogrenciler o JOIN notlar n ON n.ogrenci_id = o.id\n"
                "GROUP BY o.id ORDER BY ortalama DESC;")
    if "ortalama" in q and "ders" in q:
        return ("SELECT d.ad AS ders, ROUND(AVG(n.puan), 1) AS ortalama\n"
                "FROM dersler d JOIN notlar n ON n.ders_id = d.id\n"
                "GROUP BY d.id ORDER BY ortalama DESC;")
    if "ortalama" in q:
        return "SELECT ROUND(AVG(puan), 1) AS ortalama_puan FROM notlar;"
    if ("en yüksek" in q or "en iyi" in q) and ("not" in q or "puan" in q):
        return ("SELECT o.ad, o.soyad, d.ad AS ders, n.puan\n"
                "FROM notlar n JOIN ogrenciler o ON o.id = n.ogrenci_id\n"
                "JOIN dersler d ON d.id = n.ders_id\n"
                "ORDER BY n.puan DESC LIMIT 5;")
    if ("bölüm" in q or "bolum" in q) and ("öğrenci" in q or "ogrenci" in q):
        return ("SELECT b.ad AS bolum, COUNT(o.id) AS ogrenci_sayisi\n"
                "FROM bolumler b LEFT JOIN ogrenciler o ON o.bolum_id = b.id\n"
                "GROUP BY b.id;")
    if "kal" in q and ("not" in q or "puan" in q or "öğrenci" in q):
        return ("SELECT o.ad, o.soyad, d.ad AS ders, n.puan\n"
                "FROM notlar n JOIN ogrenciler o ON o.id = n.ogrenci_id\n"
                "JOIN dersler d ON d.id = n.ders_id WHERE n.puan < 50;")

    # Genel kalıp: tablo + (sayım) + (şehir filtresi)
    table = None
    for name, keys in TABLO_ANAHTARLARI.items():
        if any(k in q for k in keys):
            table = name
            break
    if table is None:
        return None

    where = ""
    for city in SEHIRLER:
        if _tr_lower(city) in q and table == "ogrenciler":
            where = f" WHERE sehir = '{city}'"
    year = re.search(r"(20\d\d)", q)
    if year and table == "ogrenciler":
        where += (" AND" if where else " WHERE") + f" kayit_yili = {year.group(1)}"

    if any(k in q for k in ["kaç", "sayı", "sayisi", "toplam"]):
        return f"SELECT COUNT(*) AS sayi FROM {table}{where};"
    return f"SELECT * FROM {table}{where};"


def offline_explain(sql):
    s = sql.upper()
    parts = []
    m = re.search(r"\bFROM\s+(\w+)", sql, re.IGNORECASE)
    if s.lstrip().startswith("SELECT"):
        parts.append("Bu bir SELECT sorgusudur; veritabanından veri okur, değişiklik yapmaz.")
        if m:
            parts.append(f"Veriler '{m.group(1)}' tablosundan alınır.")
    elif s.lstrip().startswith(("INSERT", "UPDATE", "DELETE")):
        parts.append("Bu sorgu veritabanındaki verileri DEĞİŞTİRİR (ekleme/güncelleme/silme).")
    elif s.lstrip().startswith(("CREATE", "DROP", "ALTER")):
        parts.append("Bu sorgu tablo yapısını değiştirir (DDL).")
    if "JOIN" in s:
        parts.append(f"{s.count('JOIN')} adet JOIN ile tablolar birleştirilir.")
    if "WHERE" in s:
        parts.append("WHERE koşulu ile satırlar filtrelenir.")
    if "GROUP BY" in s:
        parts.append("GROUP BY ile satırlar gruplanır ve her grup için özet hesaplanır.")
    for fn, desc in [("COUNT(", "sayma"), ("AVG(", "ortalama"), ("SUM(", "toplam"),
                     ("MAX(", "en büyük"), ("MIN(", "en küçük")]:
        if fn in s:
            parts.append(f"{fn[:-1]} fonksiyonu ile {desc} hesaplanır.")
    if "ORDER BY" in s:
        yon = "azalan" if "DESC" in s else "artan"
        parts.append(f"Sonuçlar {yon} şekilde sıralanır.")
    if "LIMIT" in s:
        parts.append("LIMIT ile döndürülen satır sayısı sınırlandırılır.")
    return " ".join(parts) or "Sorgu çözümlenemedi."


# --------------------------------------------------------------------------
# Dışarıya açık fonksiyonlar
# --------------------------------------------------------------------------
def text_to_sql(question):
    answer = _ask_claude(f"Şu isteği SQLite sorgusuna çevir: {question}")
    if answer:
        return {"ok": True, "sql": _clean_sql(answer), "mode": "claude"}
    sql = offline_text_to_sql(question)
    if sql:
        return {"ok": True, "sql": sql, "mode": "çevrimdışı"}
    return {"ok": False, "mode": "çevrimdışı",
            "error": "İstek anlaşılamadı. Örn: 'İstanbul'daki öğrencileri listele'"}


def explain_sql(sql):
    answer = _ask_claude(f"Bu SQL sorgusunun ne yaptığını adım adım kısaca açıkla:\n{sql}")
    if answer:
        return {"ok": True, "text": answer, "mode": "claude"}
    return {"ok": True, "text": offline_explain(sql), "mode": "çevrimdışı"}


def fix_sql(sql, error):
    answer = _ask_claude(
        f"Bu SQLite sorgusu hata verdi.\nSorgu: {sql}\nHata: {error}\n"
        "Düzeltilmiş sorguyu döndür."
    )
    if answer:
        return {"ok": True, "sql": _clean_sql(answer), "mode": "claude"}
    return {"ok": False, "mode": "çevrimdışı",
            "error": "Otomatik düzeltme için Claude API gerekir. Hata mesajını kontrol edin: "
                     + error}
