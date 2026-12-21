"""Yapay zeka SQL asistanı.

İki çalışma modu vardır:
1. Claude API (anthropic paketi kurulu ve kimlik bilgisi tanımlıysa):
   doğal dili SQL'e çevirir, sorgu açıklar, hatalı sorguyu düzeltir.
2. Çevrimdışı mod (API yoksa): Türkçe anahtar kelimelere dayalı kural
   tabanlı çeviri, açıklama ve yazım hatası düzeltme. Böylece panel
   internetsiz de çalışır.
"""
import difflib
import re

import database

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """Sen bir SQLite uzmanı olan SQL asistanısın. Kullanıcı Türkçe konuşur.
Veritabanı şeması (-> yabancı anahtarı gösterir):
{schema}

Kurallar:
- Sadece yukarıdaki tablo ve sütunları kullan.
- SQL istendiğinde SADECE tek bir SQLite sorgusu döndür; açıklama, markdown veya ``` kullanma.
- Okunabilir olsun diye tablo takma adları (o, d, n...) ve anlamlı sütun adları (AS ...) kullan.
- Açıklama istendiğinde kısa ve anlaşılır Türkçe yaz."""


# --------------------------------------------------------------------------
# Claude API modu
# --------------------------------------------------------------------------
_API_UYARISI_YAZILDI = False


def _get_client():
    try:
        import anthropic
        return anthropic.Anthropic()
    except Exception:  # paket yok ya da kimlik bilgisi yok
        return None


_API_DURUMU = None  # None: henüz denenmedi, True/False: sonuç


def ai_available():
    """Claude API'ye erişilebiliyor mu? İlk çağrıda bir kez dener, sonucu saklar."""
    global _API_DURUMU
    if _API_DURUMU is None:
        client = _get_client()
        try:
            client.with_options(max_retries=0, timeout=5).models.list(limit=1)
            _API_DURUMU = True
        except Exception:
            _API_DURUMU = False
    return _API_DURUMU


def _ask_claude(task_prompt):
    """Claude'a soru sorar; başarısız olursa None döndürür."""
    if not ai_available():
        return None
    client = _get_client()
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
        global _API_UYARISI_YAZILDI
        if not _API_UYARISI_YAZILDI:
            print(f"[asistan] Claude API kullanılamadı, çevrimdışı mod kullanılıyor: {e}")
            _API_UYARISI_YAZILDI = True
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
_TR = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def normalize(text):
    """Türkçe karakterleri sadeleştirir: 'Öğrencİ' -> 'ogrenci'."""
    text = text.replace("I", "ı").replace("İ", "i").lower()
    return text.translate(_TR)


def _has(q, *words):
    """Kelimelerden biri soruda bir kelimenin başında geçiyor mu?"""
    return any(re.search(r"(?<![a-z0-9])" + re.escape(w), q) for w in words)


_OGR = "o.ad || ' ' || o.soyad AS ogrenci"
_NOT_JOIN = ("FROM notlar n\nJOIN ogrenciler o ON o.id = n.ogrenci_id\n"
             "JOIN dersler d ON d.id = n.ders_id")

# Her kural: (zorunlu kelime grupları, SQL, açıklama). Her gruptan en az bir
# kelime soruda geçmelidir. Daha özel kurallar listede daha üstte durur.
KURALLAR = [
    ([("harf",), ("not", "puan")],
     f"SELECT {_OGR}, d.ad AS ders, n.puan,\n"
     "  CASE WHEN n.puan >= 85 THEN 'AA' WHEN n.puan >= 75 THEN 'BA'\n"
     "       WHEN n.puan >= 65 THEN 'BB' WHEN n.puan >= 55 THEN 'CB'\n"
     "       WHEN n.puan >= 50 THEN 'CC' ELSE 'FF' END AS harf_notu\n"
     f"{_NOT_JOIN}\nORDER BY ogrenci, ders;",
     "Harf notları (CASE WHEN)"),
    ([("siralamasi", "derece", "rank")],
     f"SELECT d.ad AS ders, {_OGR}, n.puan,\n"
     "  RANK() OVER (PARTITION BY d.id ORDER BY n.puan DESC) AS sira\n"
     f"{_NOT_JOIN}\nORDER BY ders, sira;",
     "Her derste öğrencilerin sıralaması (pencere fonksiyonu)"),
    ([("ozet", "istatistik", "rapor")],
     "SELECT d.ad AS ders, COUNT(n.id) AS ogrenci_sayisi,\n"
     "  ROUND(AVG(n.puan), 1) AS ortalama, MIN(n.puan) AS en_dusuk,\n"
     "  MAX(n.puan) AS en_yuksek,\n"
     "  SUM(CASE WHEN n.puan >= 50 THEN 1 ELSE 0 END) AS gecen\n"
     "FROM dersler d\nLEFT JOIN notlar n ON n.ders_id = d.id\n"
     "GROUP BY d.id\nORDER BY ortalama DESC;",
     "Ders bazında istatistik özeti"),
    ([("ortalama",), ("ustu", "uzeri", "fazla", "buyuk")],
     "SELECT o.ad, o.soyad, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\nGROUP BY o.id\n"
     "HAVING AVG(n.puan) > (SELECT AVG(puan) FROM notlar)\nORDER BY ortalama DESC;",
     "Genel ortalamanın üstündeki öğrenciler (alt sorgu)"),
    ([("ortalama",), ("alti", "dusuk", "az")],
     "SELECT o.ad, o.soyad, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\nGROUP BY o.id\n"
     "HAVING AVG(n.puan) < (SELECT AVG(puan) FROM notlar)\nORDER BY ortalama;",
     "Genel ortalamanın altındaki öğrenciler (alt sorgu)"),
    ([("ortalama",), ("bolum",)],
     "SELECT b.ad AS bolum, ROUND(AVG(n.puan), 1) AS ortalama,\n"
     "  COUNT(DISTINCT o.id) AS ogrenci_sayisi\n"
     "FROM bolumler b\nJOIN ogrenciler o ON o.bolum_id = b.id\n"
     "JOIN notlar n ON n.ogrenci_id = o.id\nGROUP BY b.id\nORDER BY ortalama DESC;",
     "Bölümlere göre not ortalaması"),
    ([("ortalama",), ("sehir",)],
     "SELECT o.sehir, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\n"
     "GROUP BY o.sehir\nORDER BY ortalama DESC;",
     "Şehirlere göre not ortalaması"),
    ([("ortalama",), ("ogretmen", "hoca")],
     "SELECT t.unvan || ' ' || t.ad || ' ' || t.soyad AS ogretmen,\n"
     "  ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogretmenler t\nJOIN dersler d ON d.ogretmen_id = t.id\n"
     "JOIN notlar n ON n.ders_id = d.id\nGROUP BY t.id\nORDER BY ortalama DESC;",
     "Öğretmenlerin derslerindeki not ortalaması"),
    ([("ortalama",), ("ders",)],
     "SELECT d.ad AS ders, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM dersler d\nJOIN notlar n ON n.ders_id = d.id\n"
     "GROUP BY d.id\nORDER BY ortalama DESC;",
     "Derslere göre not ortalaması"),
    ([("ortalama",), ("yil", "donem")],
     "SELECT o.kayit_yili, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\n"
     "GROUP BY o.kayit_yili\nORDER BY o.kayit_yili;",
     "Kayıt yılına göre not ortalaması"),
    ([("en iyi", "en basarili", "en yuksek ortalama", "birinci", "ilk 5", "ilk bes")],
     "SELECT o.ad, o.soyad, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\n"
     "GROUP BY o.id\nORDER BY ortalama DESC\nLIMIT 5;",
     "En başarılı 5 öğrenci"),
    ([("ortalama",)],
     "SELECT o.ad, o.soyad, ROUND(AVG(n.puan), 1) AS ortalama\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\n"
     "GROUP BY o.id\nORDER BY ortalama DESC;",
     "Her öğrencinin not ortalaması"),
    ([("en yuksek", "en buyuk", "maksimum")],
     f"SELECT {_OGR}, d.ad AS ders, n.puan\n{_NOT_JOIN}\nORDER BY n.puan DESC\nLIMIT 10;",
     "En yüksek 10 not"),
    ([("en dusuk", "en kotu", "minimum")],
     f"SELECT {_OGR}, d.ad AS ders, n.puan\n{_NOT_JOIN}\nORDER BY n.puan ASC\nLIMIT 10;",
     "En düşük 10 not"),
    ([("gecme orani", "basari orani", "yuzde")],
     "SELECT d.ad AS ders,\n"
     "  ROUND(100.0 * SUM(CASE WHEN n.puan >= 50 THEN 1 ELSE 0 END) / COUNT(*), 1)\n"
     "    AS gecme_yuzdesi\n"
     "FROM dersler d\nJOIN notlar n ON n.ders_id = d.id\n"
     "GROUP BY d.id\nORDER BY gecme_yuzdesi DESC;",
     "Derslerin geçme yüzdesi"),
    ([("notu olmayan", "not almamis", "hic not", "notsuz", "almamis")],
     f"SELECT d.ad AS ders, {_OGR}\n"
     "FROM ogrenciler o CROSS JOIN dersler d\n"
     "LEFT JOIN notlar n ON n.ogrenci_id = o.id AND n.ders_id = d.id\n"
     "WHERE n.id IS NULL\nORDER BY ders, ogrenci;",
     "Hangi öğrenci hangi dersi almamış (LEFT JOIN + IS NULL)"),
    ([("kalan", "kaldi", "basarisiz", "ff")],
     f"SELECT {_OGR}, d.ad AS ders, n.puan\n{_NOT_JOIN}\nWHERE n.puan < 50\nORDER BY n.puan;",
     "Dersten kalan öğrenciler (puan < 50)"),
    ([("gecen", "basarili", "gecti")],
     f"SELECT {_OGR}, d.ad AS ders, n.puan\n{_NOT_JOIN}\nWHERE n.puan >= 50\nORDER BY n.puan DESC;",
     "Dersi geçen öğrenciler (puan >= 50)"),
    ([("kredi",)],
     "SELECT o.ad, o.soyad, SUM(d.kredi) AS toplam_kredi, COUNT(*) AS ders_sayisi\n"
     "FROM ogrenciler o\nJOIN notlar n ON n.ogrenci_id = o.id\n"
     "JOIN dersler d ON d.id = n.ders_id\nGROUP BY o.id\nORDER BY toplam_kredi DESC;",
     "Öğrencilerin aldığı toplam kredi"),
    ([("ders",), ("ogretmen", "hoca", "veren")],
     "SELECT d.ad AS ders, d.kredi,\n"
     "  t.unvan || ' ' || t.ad || ' ' || t.soyad AS ogretmen\n"
     "FROM dersler d\nLEFT JOIN ogretmenler t ON t.id = d.ogretmen_id\nORDER BY d.ad;",
     "Dersler ve dersi veren öğretmenler"),
    ([("ders",), ("ogrenci",), ("kac", "sayi", "sayisi")],
     "SELECT o.ad, o.soyad, COUNT(n.id) AS ders_sayisi\n"
     "FROM ogrenciler o\nLEFT JOIN notlar n ON n.ogrenci_id = o.id\n"
     "GROUP BY o.id\nORDER BY ders_sayisi DESC;",
     "Her öğrencinin aldığı ders sayısı"),
    ([("sehir",), ("gore", "kac", "sayi", "dagilim")],
     "SELECT sehir, COUNT(*) AS ogrenci_sayisi\n"
     "FROM ogrenciler\nGROUP BY sehir\nORDER BY ogrenci_sayisi DESC;",
     "Şehirlere göre öğrenci sayısı"),
    ([("bolum",), ("gore", "kac", "sayi", "dagilim")],
     "SELECT b.ad AS bolum, COUNT(o.id) AS ogrenci_sayisi\n"
     "FROM bolumler b\nLEFT JOIN ogrenciler o ON o.bolum_id = b.id\n"
     "GROUP BY b.id\nORDER BY ogrenci_sayisi DESC;",
     "Bölümlere göre öğrenci sayısı"),
    ([("yil", "donem"), ("gore", "dagilim")],
     "SELECT kayit_yili, COUNT(*) AS ogrenci_sayisi\n"
     "FROM ogrenciler\nGROUP BY kayit_yili\nORDER BY kayit_yili;",
     "Kayıt yılına göre öğrenci sayısı"),
    ([("ogretmen", "hoca", "akademisyen")],
     "SELECT t.unvan, t.ad, t.soyad, b.ad AS bolum\n"
     "FROM ogretmenler t\nLEFT JOIN bolumler b ON b.id = t.bolum_id\nORDER BY t.soyad;",
     "Öğretmen listesi"),
    ([("karne", "transkript", "tum not", "not dokumu")],
     f"SELECT {_OGR}, d.ad AS ders, d.kredi, n.puan\n{_NOT_JOIN}\nORDER BY ogrenci, ders;",
     "Tüm öğrencilerin not dökümü"),
]

TABLO_ANAHTARLARI = [
    ("notlar", ("not", "puan")),
    ("ogrenciler", ("ogrenci",)),
    ("dersler", ("ders",)),
    ("bolumler", ("bolum",)),
    ("ogretmenler", ("ogretmen", "hoca")),
]
SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir"]
BOLUM_ANAHTARLARI = {"bilgisayar": 1, "yazilim": 2, "elektrik": 3}


def _generic_query(q):
    """Kural eşleşmezse: tablo + filtre + sayma/sıralama/limit."""
    # Filtre kelimeleri (şehir, bölüm, yıl) varsa konu öğrencilerdir
    student_hint = (any(normalize(c) in q for c in SEHIRLER)
                    or any(k in q for k in BOLUM_ANAHTARLARI)
                    or re.search(r"20\d\d", q) or "kayit" in q)
    positions = []
    for name, keys in TABLO_ANAHTARLARI:
        idx = [q.find(k) for k in keys if k in q]
        if idx:
            positions.append((min(idx), name))
    if student_hint and not any(n == "notlar" for _, n in positions):
        table = "ogrenciler"
    elif positions:
        table = sorted(positions)[0][1]
    else:
        return None, None

    conds = []
    if table == "ogrenciler":
        for city in SEHIRLER:
            if normalize(city) in q:
                conds.append(f"sehir = '{city}'")
        year = re.search(r"(20\d\d)", q)
        if year:
            op = ">" if _has(q, "sonra") else "<" if _has(q, "once") else "="
            conds.append(f"kayit_yili {op} {year.group(1)}")
        for key, bid in BOLUM_ANAHTARLARI.items():
            if key in q:
                conds.append(f"bolum_id = {bid}")
        letter = re.search(r"\b([a-z])\s*(?:harfi ile|ile baslayan|harfiyle)", q)
        if letter:
            conds.append(f"ad LIKE '{letter.group(1).upper()}%'")
    if table == "notlar":
        m = re.search(r"(\d{1,3})\W*(?:den|dan|ten|tan)?\s*(?:ustu|fazla|yuksek|buyuk)", q)
        if m:
            conds.append(f"puan > {m.group(1)}")
        m = re.search(r"(\d{1,3})\W*(?:den|dan|ten|tan)?\s*(?:alti|az|dusuk|kucuk)", q)
        if m:
            conds.append(f"puan < {m.group(1)}")
    where = ("\nWHERE " + " AND ".join(conds)) if conds else ""

    if _has(q, "kac", "sayi", "toplam", "adet"):
        return f"SELECT COUNT(*) AS sayi\nFROM {table}{where};", "Kayıt sayısı"

    order = ""
    if _has(q, "alfabe", "isme gore", "ada gore") and table != "notlar":
        order = "\nORDER BY ad"
    elif table == "notlar":
        order = "\nORDER BY puan DESC"
    limit = ""
    m = re.search(r"(?:ilk|son)?\s*\b(\d{1,3})\s*(?:tane|kisi|kayit|satir|ogrenci)", q)
    if m:
        limit = f"\nLIMIT {m.group(1)}"
    return f"SELECT *\nFROM {table}{where}{order}{limit};", f"'{table}' tablosundan listeleme"


def offline_text_to_sql(question):
    """Türkçe soruyu SQL'e çevirir. (sql, açıklama) döndürür."""
    q = normalize(question)
    for groups, sql, desc in KURALLAR:
        if all(_has(q, *g) for g in groups):
            return sql, desc
    return _generic_query(q)


def offline_explain(sql):
    s = sql.upper()
    parts = []
    m = re.search(r"\bFROM\s+(\w+)", sql, re.IGNORECASE)
    if s.lstrip().startswith(("SELECT", "WITH")):
        parts.append("• Bu bir SELECT sorgusudur; veritabanından veri okur, değişiklik yapmaz.")
        if m:
            parts.append(f"• Ana veri kaynağı '{m.group(1)}' tablosudur.")
    elif s.lstrip().startswith(("INSERT", "UPDATE", "DELETE")):
        parts.append("• Bu sorgu veritabanındaki verileri DEĞİŞTİRİR (ekleme/güncelleme/silme).")
    elif s.lstrip().startswith(("CREATE", "DROP", "ALTER")):
        parts.append("• Bu sorgu tablo yapısını değiştirir (DDL).")
    joins = re.findall(r"\bJOIN\s+(\w+)", sql, re.IGNORECASE)
    if joins:
        tur = "LEFT JOIN (eşleşmeyen satırlar da gelir)" if "LEFT JOIN" in s else "JOIN"
        parts.append(f"• {tur} ile şu tablolar birleştirilir: {', '.join(joins)}.")
    if "WHERE" in s:
        parts.append("• WHERE koşulu ile satırlar filtrelenir.")
    if re.search(r"\(\s*SELECT", s):
        parts.append("• İç içe bir alt sorgu (subquery) kullanılır.")
    if "GROUP BY" in s:
        parts.append("• GROUP BY ile satırlar gruplanır, her grup için özet hesaplanır.")
    if "HAVING" in s:
        parts.append("• HAVING ile gruplar özet değerlere göre filtrelenir.")
    for fn, desc in [("COUNT(", "sayma"), ("AVG(", "ortalama"), ("SUM(", "toplam"),
                     ("MAX(", "en büyük değer"), ("MIN(", "en küçük değer"),
                     ("ROUND(", "yuvarlama")]:
        if fn in s:
            parts.append(f"• {fn[:-1]} fonksiyonu ile {desc} hesaplanır.")
    if "CASE" in s:
        parts.append("• CASE WHEN ile koşula göre farklı değer üretilir.")
    if " OVER" in s:
        parts.append("• OVER(...) ile pencere fonksiyonu kullanılır (satırları gruplamadan sıralama).")
    if "ORDER BY" in s:
        yon = "azalan (büyükten küçüğe)" if "DESC" in s else "artan (küçükten büyüğe)"
        parts.append(f"• Sonuçlar {yon} şekilde sıralanır.")
    if "LIMIT" in s:
        parts.append("• LIMIT ile döndürülen satır sayısı sınırlandırılır.")
    return "\n".join(parts) or "Sorgu çözümlenemedi."


def _closest(word, candidates):
    """Yazım hatası düzeltmek için en yakın adı bulur."""
    match = difflib.get_close_matches(word.lower(), candidates, n=1, cutoff=0.6)
    return match[0] if match else None


ESANLAMLI_SUTUNLAR = {"isim": "ad", "adi": "ad", "soyisim": "soyad", "soyadi": "soyad",
                      "il": "sehir", "not": "puan", "yil": "kayit_yili", "yili": "kayit_yili"}


def offline_fix(sql, error):
    """Sık hataları düzeltir: yanlış yazılmış tablo/sütun adı veya anahtar kelime."""
    schema = database.get_schema()
    tables = [t["name"] for t in schema]
    columns = sorted({c["name"] for t in schema for c in t["columns"]})

    m = re.search(r"no such table: (\w+)", error)
    if m and (fix := _closest(m.group(1), tables)):
        return re.sub(rf"\b{m.group(1)}\b", fix, sql)
    m = re.search(r"no such column: (?:\w+\.)?(\w+)", error)
    if m and (fix := ESANLAMLI_SUTUNLAR.get(normalize(m.group(1)))
              or _closest(m.group(1), columns)):
        return re.sub(rf"\b{m.group(1)}\b", fix, sql)
    keywords = ["select", "from", "where", "group", "order", "join", "limit", "having"]
    m = re.search(r'near "(\w+)"', error)
    if m and (fix := _closest(m.group(1), keywords)):
        return re.sub(rf"\b{m.group(1)}\b", fix.upper(), sql)
    return None


# --------------------------------------------------------------------------
# Dışarıya açık fonksiyonlar
# --------------------------------------------------------------------------
ORNEK_SORULAR = [
    "Her öğrencinin not ortalaması",
    "En başarılı 5 öğrenci",
    "Ortalamanın üstündeki öğrenciler",
    "Bölümlere göre not ortalaması",
    "Şehirlere göre öğrenci sayısı",
    "Dersten kalan öğrenciler",
    "Harf notlarını göster",
    "Derslerin geçme oranı",
    "Ders istatistik özeti",
    "Her derste öğrenci sıralaması",
    "Dersler ve dersi veren hocalar",
    "İstanbul'daki bilgisayar öğrencileri",
    "2023'ten sonra kayıt olan öğrenciler",
    "80'den yüksek notlar",
    "Hangi öğrenci hangi dersi almamış",
]


def text_to_sql(question):
    answer = _ask_claude(f"Şu isteği SQLite sorgusuna çevir: {question}")
    if answer:
        return {"ok": True, "sql": _clean_sql(answer), "mode": "claude",
                "description": "Claude tarafından oluşturuldu"}
    sql, desc = offline_text_to_sql(question)
    if sql:
        return {"ok": True, "sql": sql, "mode": "çevrimdışı", "description": desc}
    return {"ok": False, "mode": "çevrimdışı",
            "error": "İstek anlaşılamadı. Örnek sorulardan birini deneyin, örn: "
                     "'Bölümlere göre not ortalaması'"}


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
    fixed = offline_fix(sql, error or "")
    if fixed and fixed != sql:
        return {"ok": True, "sql": fixed, "mode": "çevrimdışı"}
    return {"ok": False, "mode": "çevrimdışı",
            "error": "Otomatik düzeltme bulunamadı. Hata mesajını kontrol edin: " + (error or "")}
