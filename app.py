"""Web SQL Asistan Paneli - Flask uygulaması.

Aşama 2: Veritabanı bağlantısı ve şema görüntüleyici.
"""
from flask import Flask, jsonify, render_template

import database

app = Flask(__name__)
app.config["SECRET_KEY"] = "gelistirme-anahtari"

database.init_db()


@app.route("/")
def index():
    return render_template("index.html", schema=database.get_schema())


@app.route("/api/schema")
def api_schema():
    return jsonify(database.get_schema())


if __name__ == "__main__":
    app.run(debug=True)
