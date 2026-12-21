"""Web SQL Asistan Paneli - Flask uygulaması.

Aşama 1: Proje iskeleti ve ana sayfa.
"""
from flask import Flask, render_template

app = Flask(__name__)
app.config["SECRET_KEY"] = "gelistirme-anahtari"


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)
