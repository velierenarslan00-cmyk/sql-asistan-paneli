"""Panelin otomatik testleri. Çalıştırmak için: python -m pytest"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test.db")
    import database
    monkeypatch.setattr(database, "DB_PATH", db_file)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    import assistant
    monkeypatch.setattr(assistant, "_get_client", lambda: None)  # çevrimdışı mod
    import app as app_module
    database.init_db()
    app_module.history.init_history()
    return app_module.app.test_client()


def test_ana_sayfa(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "SQL Asistan" in r.get_data(as_text=True)


def test_sema(client):
    names = [t["name"] for t in client.get("/api/schema").json]
    assert names == ["bolumler", "dersler", "notlar", "ogrenciler"]


def test_select_sorgusu(client):
    r = client.post("/api/query", json={"sql": "SELECT COUNT(*) AS n FROM ogrenciler"})
    assert r.status_code == 200
    assert r.json["rows"] == [[8]]


def test_hatali_sorgu(client):
    r = client.post("/api/query", json={"sql": "SELEC * FROM x"})
    assert r.status_code == 400
    assert "SQL hatası" in r.json["error"]


def test_salt_okunur_mod_yazmayi_engeller(client):
    r = client.post("/api/query", json={"sql": "DELETE FROM notlar"})
    assert r.status_code == 400
    assert r.json["blocked"] is True
    n = client.post("/api/query", json={"sql": "SELECT COUNT(*) FROM notlar"}).json
    assert n["rows"] == [[21]]


def test_salt_okunur_kapaliyken_yazma(client):
    r = client.post("/api/query", json={
        "sql": "UPDATE dersler SET kredi = 5 WHERE id = 1", "read_only": False})
    assert r.status_code == 200
    assert r.json["affected"] == 1


def test_gecmis_kaydedilir_ve_temizlenir(client):
    client.post("/api/query", json={"sql": "SELECT 1"})
    assert client.get("/api/history").json[0]["sql"] == "SELECT 1"
    client.delete("/api/history")
    assert client.get("/api/history").json == []


def test_csv_disa_aktarma(client):
    r = client.post("/api/export", data={"sql": "SELECT ad, kredi FROM dersler"})
    assert r.status_code == 200
    text = r.get_data(as_text=True)
    assert "ad,kredi" in text and "Algoritmalar" in text


def test_asistan_dogal_dil_to_sql(client):
    r = client.post("/api/assistant/sql", json={"question": "Ankara'daki öğrencileri listele"})
    assert r.json["ok"]
    sql = r.json["sql"]
    rows = client.post("/api/query", json={"sql": sql}).json["rows"]
    assert len(rows) == 2


def test_asistan_aciklama(client):
    r = client.post("/api/assistant/explain",
                    json={"sql": "SELECT * FROM notlar WHERE puan > 50 ORDER BY puan DESC"})
    assert "WHERE" in r.json["text"]


def test_guvenlik_modulu():
    import security
    assert security.is_write_query("  -- yorum\nDROP TABLE x")
    assert not security.is_write_query("SELECT * FROM t")
    assert security.is_dangerous("DELETE FROM t")
    assert not security.is_dangerous("DELETE FROM t WHERE id = 1")
