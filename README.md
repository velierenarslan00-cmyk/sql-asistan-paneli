# Web SQL Asistan Paneli

Python (Flask) ile geliştirilen, tarayıcı üzerinden SQL sorguları yazıp
çalıştırmaya ve **yapay zeka asistanından** yardım almaya yarayan web paneli.

## Özellikler

| Özellik | Açıklama |
|---|---|
| 🤖 Yapay zeka asistanı | Türkçe isteği SQL'e çevirir (25+ soru türü), sorguyu açıklar, hatalı sorguyu düzeltir |
| ✏️ Renkli SQL editörü | Sözdizimi renklendirme, satır numaraları, Ctrl+Enter, Tab girintisi, tek tıkla biçimlendirme |
| 📊 Sonuç tablosu ve grafik | Sütuna tıklayarak sıralama, sonuçlarda arama, sayısal sonuçlar için çubuk grafik |
| 📚 Hazır sorgu kütüphanesi | Temelden ileri seviyeye (JOIN, alt sorgu, CTE, pencere fonksiyonu) 23 örnek sorgu |
| 🗂️ Şema gezgini | Tablolar, sütunlar, birincil/yabancı anahtarlar; sütuna tıklayınca editöre ekler |
| 🕘 Sorgu geçmişi | Çalıştırılan sorgular saklanır, tıklayınca editöre yüklenir |
| ⬇ Dışa aktarma | CSV indirme ve Excel'e yapıştırılabilir panoya kopyalama |
| 🔒 Salt-okunur mod | Veri değiştiren sorguları iki katmanda engeller (anahtar kelime + SQLite `query_only`) |
| 📈 İstatistik kartları | Tablo, kayıt, sorgu sayısı ve başarı oranı |
| 🌙 Koyu / açık tema | Tercih tarayıcıda hatırlanır |
| ↺ Veritabanı sıfırlama | Örnek veriyi tek tıkla ilk haline döndürür |

## Kurulum ve Çalıştırma

**Tek tıkla (Windows):** `baslat.bat` dosyasına çift tıklayın. Eksik paketleri kurar,
paneli başlatır ve tarayıcıyı açar.

**Elle:**

```bash
pip install -r requirements.txt
python app.py
```

Tarayıcıda `http://127.0.0.1:5000` adresini açın.

### Yapay zeka modu

Asistan iki modda çalışır:

1. **Claude API modu:** Anthropic kimlik bilgisi tanımlıysa (`ant auth login`
   ya da `ANTHROPIC_API_KEY` ortam değişkeni) Claude modeli (`claude-opus-5-5`)
   kullanılır. Veritabanı şeması modele sistem istemi olarak verilir.
2. **Çevrimdışı mod:** API yoksa, Türkçe anahtar kelimelere dayalı kural
   tabanlı çeviri yapılır (örn. "İstanbul'daki öğrenciler",
   "her öğrencinin not ortalaması", "bölümlere göre öğrenci sayısı").

## Proje Yapısı

```
sql-asistan-paneli/
├── app.py            # Flask uygulaması ve API uç noktaları
├── database.py       # SQLite bağlantısı, örnek veri, şema bilgisi
├── query_runner.py   # Sorgu çalıştırma
├── history.py        # Sorgu geçmişi
├── assistant.py      # Yapay zeka asistanı (Claude API + çevrimdışı mod)
├── security.py       # Salt-okunur mod ve tehlikeli sorgu kontrolü
├── library.py        # Hazır sorgu kütüphanesi
├── baslat.bat        # Windows için tek tıkla başlatma
├── templates/        # HTML şablonları (Jinja2)
├── static/           # CSS ve JavaScript
└── tests/            # pytest testleri
```

## API Uç Noktaları

| Yöntem | Yol | Açıklama |
|---|---|---|
| GET | `/api/schema` | Veritabanı şeması |
| POST | `/api/query` | `{"sql": "...", "read_only": true}` sorgu çalıştırır |
| GET / DELETE | `/api/history` | Geçmişi listeler / temizler |
| POST | `/api/export` | Sonucu CSV olarak indirir |
| POST | `/api/assistant/sql` | `{"question": "..."}` → SQL |
| POST | `/api/assistant/explain` | `{"sql": "..."}` → açıklama |
| POST | `/api/assistant/fix` | `{"sql": "...", "error": "..."}` → düzeltilmiş SQL |
| GET | `/api/library` | Hazır sorgu kütüphanesi |
| GET | `/api/examples` | Asistan için örnek sorular |
| GET | `/api/stats` | Panel istatistikleri |
| POST | `/api/reset` | Örnek veritabanını sıfırlar |

## Testler

```bash
pip install pytest
python -m pytest
```

## Örnek Veritabanı

`bolumler`, `ogretmenler`, `ogrenciler` (20), `dersler` (6), `notlar` (80) tablolarından
oluşan bir okul veritabanı ilk çalıştırmada otomatik oluşturulur (`ornek.db`).

## Geliştirme Aşamaları

- [x] **Aşama 1:** Proje iskeleti (Flask, şablonlar, stil dosyası)
- [x] **Aşama 2:** SQLite örnek veritabanı ve şema görüntüleyici
- [x] **Aşama 3:** SQL editörü, sorgu çalıştırma ve sonuç tablosu
- [x] **Aşama 4:** Sorgu geçmişi ve CSV dışa aktarma
- [x] **Aşama 5:** Yapay zeka asistanı (doğal dil → SQL, açıklama, düzeltme)
- [x] **Aşama 6:** Güvenlik (salt-okunur mod), otomatik testler ve dokümantasyon
- [x] **Aşama 7:** Gelişmiş asistan (25+ soru türü, yazım hatası düzeltme), hazır sorgu kütüphanesi,
  öğretmenler tablosu ve daha zengin örnek veri, istatistik API'si, veritabanı sıfırlama
- [x] **Aşama 8:** Yeni arayüz: kenar çubuklu modern tasarım, renkli SQL editörü, grafik görünümü,
  sıralanabilir/aranabilir sonuç tablosu, koyu tema, istatistik kartları, bildirimler
