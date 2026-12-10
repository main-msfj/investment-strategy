"""Interfaz web simple: python app.py  →  http://127.0.0.1:5000"""
from __future__ import annotations

import csv
from pathlib import Path

from flask import Flask, render_template, request

from screener.core import evaluate_many

app = Flask(__name__)


def parse(raw: str) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for line in raw.replace(",", " ").splitlines():
        parts = line.split()
        if not parts or parts[0].lower() == "ticker":
            continue
        try:
            out[parts[0].upper()] = float(parts[1]) if len(parts) > 1 else None
        except ValueError:
            out[parts[0].upper()] = None
    return out


def default_raw() -> str:
    path = Path(__file__).with_name("tickers.csv")
    if not path.exists():
        return "PG 174.5\nKO 96.3"
    with path.open(newline="") as f:
        return "\n".join(f"{r['ticker']} {r.get('price') or ''}".strip() for r in csv.DictReader(f))


@app.route("/", methods=["GET", "POST"])
def index():
    raw = request.form.get("tickers", "") if request.method == "POST" else default_raw()
    rows, errors = evaluate_many(parse(raw)) if request.method == "POST" else ([], [])
    return render_template("index.html", raw=raw, rows=rows, errors=errors, show_form=True, as_of=None)


if __name__ == "__main__":
    app.run(debug=True)
