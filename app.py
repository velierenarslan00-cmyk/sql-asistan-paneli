"""Web SQL Asistan Paneli - Flask uygulaması.

Aşama 3: SQL editörü ve sorgu çalıştırma.
"""
from flask import Flask, jsonify, render_template, request

import database
import query_runner

app = Flask(__name__)
app.config["SECRET_KEY"] = "gelistirme-anahtari"

database.init_db()


@app.route("/")
def index():
    return render_template("index.html", schema=database.get_schema())


@app.route("/api/schema")
def api_schema():
    return jsonify(database.get_schema())


@app.route("/api/query", methods=["POST"])
def api_query():
    data = request.get_json(silent=True) or {}
    result = query_runner.run_query(data.get("sql", ""))
    return jsonify(result), (200 if result["ok"] else 400)


if __name__ == "__main__":
    app.run(debug=True)
