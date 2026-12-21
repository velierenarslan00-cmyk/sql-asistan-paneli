"""Hazır sorgu kütüphanesi: SQL konularını öğreten örnek sorgular."""

KUTUPHANE = [
    {"kategori": "Temel Sorgular", "sorgular": [
        {"baslik": "Tüm öğrenciler", "sql": "SELECT * FROM ogrenciler;"},
        {"baslik": "Belirli sütunlar", "sql": "SELECT ad, soyad, sehir FROM ogrenciler;"},
        {"baslik": "WHERE ile filtreleme",
         "sql": "SELECT ad, soyad, kayit_yili\nFROM ogrenciler\nWHERE sehir = 'İstanbul';"},
        {"baslik": "Birden çok koşul (AND / OR)",
         "sql": "SELECT ad, soyad, sehir, kayit_yili\nFROM ogrenciler\n"
                "WHERE (sehir = 'Ankara' OR sehir = 'İzmir') AND kayit_yili >= 2023;"},
        {"baslik": "LIKE ile arama",
         "sql": "SELECT ad, soyad FROM ogrenciler\nWHERE ad LIKE 'E%' OR soyad LIKE '%an';"},
        {"baslik": "IN ve BETWEEN",
         "sql": "SELECT * FROM notlar\nWHERE ders_id IN (1, 2) AND puan BETWEEN 70 AND 90;"},
        {"baslik": "Sıralama ve LIMIT",
         "sql": "SELECT * FROM notlar\nORDER BY puan DESC\nLIMIT 10;"},
        {"baslik": "Tekrarsız değerler (DISTINCT)",
         "sql": "SELECT DISTINCT sehir FROM ogrenciler ORDER BY sehir;"},
    ]},
    {"kategori": "Toplama ve Gruplama", "sorgular": [
        {"baslik": "COUNT / AVG / MIN / MAX",
         "sql": "SELECT COUNT(*) AS not_sayisi, ROUND(AVG(puan), 2) AS ortalama,\n"
                "       MIN(puan) AS en_dusuk, MAX(puan) AS en_yuksek\nFROM notlar;"},
        {"baslik": "GROUP BY ile şehir dağılımı",
         "sql": "SELECT sehir, COUNT(*) AS ogrenci_sayisi\nFROM ogrenciler\n"
                "GROUP BY sehir\nORDER BY ogrenci_sayisi DESC;"},
        {"baslik": "HAVING ile grup filtresi",
         "sql": "SELECT ogrenci_id, ROUND(AVG(puan), 1) AS ortalama\nFROM notlar\n"
                "GROUP BY ogrenci_id\nHAVING AVG(puan) >= 70;"},
    ]},
    {"kategori": "Tablo Birleştirme (JOIN)", "sorgular": [
        {"baslik": "INNER JOIN: öğrenci + bölüm",
         "sql": "SELECT o.ad, o.soyad, b.ad AS bolum\nFROM ogrenciler o\n"
                "JOIN bolumler b ON b.id = o.bolum_id;"},
        {"baslik": "3 tablo JOIN: not dökümü",
         "sql": "SELECT o.ad || ' ' || o.soyad AS ogrenci, d.ad AS ders, n.puan\n"
                "FROM notlar n\nJOIN ogrenciler o ON o.id = n.ogrenci_id\n"
                "JOIN dersler d ON d.id = n.ders_id\nORDER BY ogrenci;"},
        {"baslik": "LEFT JOIN: dersi olmayan öğretmenler dahil",
         "sql": "SELECT t.ad, t.soyad, COUNT(d.id) AS ders_sayisi\nFROM ogretmenler t\n"
                "LEFT JOIN dersler d ON d.ogretmen_id = t.id\nGROUP BY t.id;"},
        {"baslik": "Bölüm bazında not ortalaması",
         "sql": "SELECT b.ad AS bolum, ROUND(AVG(n.puan), 1) AS ortalama\nFROM bolumler b\n"
                "JOIN ogrenciler o ON o.bolum_id = b.id\nJOIN notlar n ON n.ogrenci_id = o.id\n"
                "GROUP BY b.id\nORDER BY ortalama DESC;"},
    ]},
    {"kategori": "İleri Seviye", "sorgular": [
        {"baslik": "Alt sorgu: ortalamanın üstü",
         "sql": "SELECT o.ad, o.soyad, n.puan\nFROM notlar n\n"
                "JOIN ogrenciler o ON o.id = n.ogrenci_id\n"
                "WHERE n.puan > (SELECT AVG(puan) FROM notlar)\nORDER BY n.puan DESC;"},
        {"baslik": "CASE WHEN: harf notu",
         "sql": "SELECT ogrenci_id, ders_id, puan,\n"
                "  CASE WHEN puan >= 85 THEN 'AA' WHEN puan >= 70 THEN 'BB'\n"
                "       WHEN puan >= 50 THEN 'CC' ELSE 'FF' END AS harf\nFROM notlar;"},
        {"baslik": "WITH (CTE) kullanımı",
         "sql": "WITH ortalamalar AS (\n  SELECT ogrenci_id, AVG(puan) AS ort\n"
                "  FROM notlar GROUP BY ogrenci_id\n)\n"
                "SELECT o.ad, o.soyad, ROUND(a.ort, 1) AS ortalama\n"
                "FROM ortalamalar a\nJOIN ogrenciler o ON o.id = a.ogrenci_id\n"
                "WHERE a.ort > 70\nORDER BY a.ort DESC;"},
        {"baslik": "Pencere fonksiyonu: RANK()",
         "sql": "SELECT d.ad AS ders, o.ad AS ogrenci, n.puan,\n"
                "  RANK() OVER (PARTITION BY d.id ORDER BY n.puan DESC) AS sira\n"
                "FROM notlar n\nJOIN ogrenciler o ON o.id = n.ogrenci_id\n"
                "JOIN dersler d ON d.id = n.ders_id;"},
        {"baslik": "Geçme yüzdesi",
         "sql": "SELECT d.ad AS ders,\n"
                "  ROUND(100.0 * SUM(n.puan >= 50) / COUNT(*), 1) AS gecme_yuzdesi\n"
                "FROM dersler d\nJOIN notlar n ON n.ders_id = d.id\nGROUP BY d.id;"},
    ]},
    {"kategori": "Veri Değiştirme (salt-okunur kapalı)", "sorgular": [
        {"baslik": "INSERT: yeni öğrenci",
         "sql": "INSERT INTO ogrenciler (ad, soyad, sehir, bolum_id, kayit_yili)\n"
                "VALUES ('Yeni', 'Öğrenci', 'Ankara', 1, 2025);"},
        {"baslik": "UPDATE: not güncelleme",
         "sql": "UPDATE notlar SET puan = puan + 5\nWHERE ders_id = 1 AND puan < 95;"},
        {"baslik": "DELETE: kayıt silme",
         "sql": "DELETE FROM ogrenciler WHERE ad = 'Yeni';"},
    ]},
]
