"""Web SQL Asistan Paneli - Flask uygulaması.

Aşama 4: Sorgu geçmişi ve CSV dışa aktarma.
"""
import csv
import io

from flask import Flask, Response, jsonify, render_template, request

import database
import history
import query_runner

app = Flask(__name__)
app.config["SECRET_KEY"] = "gelistirme-anahtari"

database.init_db()
history.init_history()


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
    result = query_runner.run_query(sql)
    if sql.strip():
        history.add_entry(sql.strip(), result, data.get("source", "editor"))
    return jsonify(result), (200 if result["ok"] else 400)


@app.route("/api/history", methods=["GET", "DELETE"])
def api_history():
    if request.method == "DELETE":
        history.clear()
        return jsonify({"ok": True})
    return jsonify(history.list_entries())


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
