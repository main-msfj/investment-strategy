"""Interfaz web: python app.py  →  http://127.0.0.1:5000

/          Explorador: todas las acciones de EE. UU. agrupadas por sector (Yahoo Finance)
/evaluar   Evalúa las seleccionadas con Buffett + Graham + Piotroski (SEC)
/manual    Formulario manual: TICKER precio por línea
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for

from screener.core import evaluate_many
from screener.universe import SECTORS_ES, load_universe

app = Flask(__name__)
MAX_EVAL = 40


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


def render_explorer(rows, ts, eval_url="/evaluar", refresh_url="/?refresh=1"):
    return render_template(
        "explorer.html", total=len(rows), as_of=datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M"),
        rows_json=json.dumps(rows).replace("</", "<\\/"), sectors_json=json.dumps(list(SECTORS_ES.values())),
        max_eval=MAX_EVAL, eval_url=eval_url, refresh_url=refresh_url)


@app.route("/")
def explorer():
    rows, ts = load_universe(refresh=request.args.get("refresh") == "1")
    if request.args.get("refresh") == "1":
        return redirect(url_for("explorer"))
    return render_explorer(rows, ts)


@app.route("/evaluar", methods=["POST"])
def evaluate_selected():
    tickers = request.form.get("tickers", "").split()[:MAX_EVAL]
    universe = {r["symbol"]: r for r in load_universe()[0]}
    prices = {t: (universe.get(t) or {}).get("regularMarketPrice") for t in tickers}
    rows, errors = evaluate_many(prices)
    for r in rows:
        r["sector_es"] = (universe.get(r["ticker"]) or {}).get("sector_es")
    raw = "\n".join(f"{t} {p or ''}".strip() for t, p in prices.items())
    return render_template("index.html", raw=raw, rows=rows, errors=errors, show_form=True,
                           as_of=datetime.now().strftime("%d/%m/%Y"), back=True)


@app.route("/manual", methods=["GET", "POST"])
def manual():
    raw = request.form.get("tickers", "") if request.method == "POST" else default_raw()
    rows, errors = evaluate_many(parse(raw)) if request.method == "POST" else ([], [])
    return render_template("index.html", raw=raw, rows=rows, errors=errors, show_form=True, as_of=None, back=True)


if __name__ == "__main__":
    app.run(debug=True)
