"""Web SQL Asistan Paneli - Flask uygulaması.

Aşamalar:
 1. Proje iskeleti
 2. Örnek veritabanı ve şema görüntüleyici
 3. SQL editörü ve sorgu çalıştırma
 4. Sorgu geçmişi ve CSV dışa aktarma
 5. Yapay zeka asistanı (doğal dil -> SQL, açıklama, düzeltme)
 6. Güvenlik (salt-okunur mod), testler ve dokümantasyon
 7. Gelişmiş asistan, hazır sorgu kütüphanesi, istatistikler, veritabanı sıfırlama
 8. Yeni arayüz tasarımı
"""
import csv
import io
import threading

from flask import Flask, Response, jsonify, render_template, request

import assistant
import database
import history
import library
import query_runner

app = Flask(__name__)
app.config["SECRET_KEY"] = "gelistirme-anahtari"

database.init_db()
history.init_history()
# Claude API erişimini arka planda kontrol et (ilk istek beklemesin)
threading.Thread(target=assistant.ai_available, daemon=True).start()


@app.route("/")
def index():
    return render_template("index.html", schema=database.get_schema())


@app.route("/api/schema")
def api_schema():
    return jsonify(database.get_schema())


@app.route("/api/query", methods=["POST"])
def api_query():
    data = request.get_json(silent=True) or {}
    sql = data.get("sql", "")
    read_only = bool(data.get("read_only", True))
    result = query_runner.run_query(sql, read_only=read_only)
    if sql.strip():
        history.add_entry(sql.strip(), result, data.get("source", "editor"))
    return jsonify(result), (200 if result["ok"] else 400)


@app.route("/api/history", methods=["GET", "DELETE"])
def api_history():
    if request.method == "DELETE":
        history.clear()
        return jsonify({"ok": True})
    return jsonify(history.list_entries())


@app.route("/api/assistant/sql", methods=["POST"])
def api_assistant_sql():
    question = (request.get_json(silent=True) or {}).get("question", "").strip()
    if not question:
        return jsonify({"ok": False, "error": "Lütfen bir soru yazın."}), 400
    return jsonify(assistant.text_to_sql(question))


@app.route("/api/assistant/explain", methods=["POST"])
def api_assistant_explain():
    sql = (request.get_json(silent=True) or {}).get("sql", "").strip()
    if not sql:
        return jsonify({"ok": False, "error": "Açıklanacak sorgu yok."}), 400
    return jsonify(assistant.explain_sql(sql))


@app.route("/api/assistant/fix", methods=["POST"])
def api_assistant_fix():
    data = request.get_json(silent=True) or {}
    return jsonify(assistant.fix_sql(data.get("sql", ""), data.get("error", "")))


@app.route("/api/library")
def api_library():
    return jsonify(library.KUTUPHANE)


@app.route("/api/examples")
def api_examples():
    return jsonify(assistant.ORNEK_SORULAR)


@app.route("/api/stats")
def api_stats():
    schema = database.get_schema()
    entries = history.list_entries(limit=1000)
    return jsonify({
        "table_count": len(schema),
        "total_rows": sum(t["row_count"] for t in schema),
        "query_count": len(entries),
        "success_rate": round(100 * sum(e["basarili"] for e in entries) / len(entries))
        if entries else None,
        "ai_mode": "claude" if assistant.ai_available() else "çevrimdışı",
    })


@app.route("/api/reset", methods=["POST"])
def api_reset():
    database.reset_sample_data()
    return jsonify({"ok": True, "message": "Örnek veritabanı sıfırlandı."})


@app.route("/api/export", methods=["POST"])
def api_export():
    sql = request.form.get("sql", "")
    result = query_runner.run_query(sql)
    if not result["ok"] or not result["columns"]:
        return jsonify({"ok": False,
                        "error": result.get("error", "Dışa aktarılacak sonuç yok.")}), 400
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(result["columns"])
    writer.writerows(result["rows"])
    # Excel'in Türkçe karakterleri doğru açması için BOM ekliyoruz
    return Response(
        "﻿" + buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sorgu_sonucu.csv"},
    )


if __name__ == "__main__":
    app.run(debug=True)
