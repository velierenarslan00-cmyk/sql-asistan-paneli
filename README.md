# Web SQL Asistan Paneli

Python (Flask) ile geliştirilen, tarayıcı üzerinden SQL sorguları yazıp
çalıştırmaya ve yapay zeka asistanından yardım almaya yarayan web paneli.

## Kurulum

```bash
pip install -r requirements.txt
python app.py
```

Tarayıcıda `http://127.0.0.1:5000` adresini açın.

## Geliştirme Aşamaları

- [x] **Aşama 1:** Proje iskeleti (Flask, şablonlar, stil dosyası)
- [x] **Aşama 2:** SQLite örnek veritabanı (öğrenci/ders/not) ve şema görüntüleyici
- [x] **Aşama 3:** SQL editörü, sorgu çalıştırma ve sonuç tablosu
- [x] **Aşama 4:** Sorgu geçmişi (tıklayınca editöre yükleme) ve CSV dışa aktarma
- [x] **Aşama 5:** Yapay zeka asistanı — Türkçe soruyu SQL'e çevirme, sorgu açıklama, hatalı sorguyu düzeltme
  (Claude API varsa onu kullanır, yoksa kural tabanlı çevrimdışı moda geçer)
