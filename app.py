"""Interfaz web: python app.py  →  http://127.0.0.1:5000

Pantallas (menú lateral):  Mis acciones · Todas las acciones · Análisis
API:  /api/universe  /api/my  /api/quotes  /api/analyze
Rutas anteriores: /manual (formulario TICKER precio)
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from screener.core import evaluate_many, to_json
from screener.portfolio import load_my, quote, save_my
from screener.risk import risk_metrics
from screener.universe import SECTORS_ES, load_universe

app = Flask(__name__)
PHOTO_DIR = Path(__file__).with_name("static") / "investors"


def photos(embed: bool = False) -> str:
    """{id: url} de las fotos en static/investors/<id>.jpg|png|webp. embed=True las incrusta (vista sin servidor)."""
    import base64
    out = {}
    for f in sorted(PHOTO_DIR.glob("*")) if PHOTO_DIR.exists() else []:
        mime = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".webp": "webp"}.get(f.suffix.lower())
        if mime:
            out[f.stem] = (f"data:image/{mime};base64," + base64.b64encode(f.read_bytes()).decode()) if embed \
                else f"/static/investors/{f.name}"
    return json.dumps(out)
MAX_EVAL = 40
_quote_cache: dict[str, dict] = {}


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


def quotes_for(tickers: list[str]) -> dict[str, dict]:
    universe = {r["symbol"]: r for r in load_universe()[0]}
    out = {}
    for t in tickers:
        if t in universe:
            out[t] = universe[t]
        else:
            if t not in _quote_cache:
                q = quote(t)
                if q:
                    _quote_cache[t] = q
            if t in _quote_cache:
                out[t] = _quote_cache[t]
    return out


def analyze(tickers: list[str]) -> dict:
    tickers = [t.upper() for t in tickers][:MAX_EVAL]
    qs = quotes_for(tickers)
    risk = safe_risk(tickers)
    rows, errors = evaluate_many({t: (qs.get(t) or {}).get("regularMarketPrice") for t in tickers},
                                 {t: (qs.get(t) or {}).get("sector") for t in tickers},
                                 {t: (risk.get(t) or {}).get("trend") for t in tickers})
    for r in rows:
        r["sector_es"] = (qs.get(r["ticker"]) or {}).get("sector_es")
        r["risk"] = risk.get(r["ticker"])
    return {"results": [to_json(r) for r in rows], "errors": [{"ticker": t, "error": e} for t, e in errors],
            "risk": risk}


def safe_risk(tickers: list[str]) -> dict:
    try:
        return risk_metrics(tickers)
    except Exception:
        return {}


def my_payload(tickers: list[str]) -> dict:
    return {"tickers": tickers, "quotes": quotes_for(tickers), "risk": safe_risk(tickers)}


@app.route("/")
def home():
    rows, ts = load_universe()
    return render_template("app.html", static_data=None, sectors_json=json.dumps(list(SECTORS_ES.values())), photos_json=photos(),
                           max_eval=MAX_EVAL, as_of=datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M"))


@app.get("/api/universe")
def api_universe():
    rows, ts = load_universe(refresh=request.args.get("refresh") == "1")
    return jsonify({"rows": rows, "ts": ts})


@app.get("/api/my")
def api_my_get():
    return jsonify(my_payload(load_my()))


@app.post("/api/my")
def api_my_add():
    t = (request.json or {}).get("ticker", "").upper().strip()
    tickers = load_my()
    if t and t not in tickers:
        tickers = save_my(tickers + [t])
    return jsonify(my_payload(tickers))


@app.delete("/api/my/<ticker>")
def api_my_remove(ticker):
    return jsonify(my_payload(save_my([t for t in load_my() if t != ticker.upper()])))


@app.post("/api/analyze")
def api_analyze():
    return jsonify(analyze((request.json or {}).get("tickers", [])))


@app.route("/manual", methods=["GET", "POST"])
def manual():
    raw = request.form.get("tickers", "") if request.method == "POST" else default_raw()
    rows, errors = evaluate_many(parse(raw)) if request.method == "POST" else ([], [])
    return render_template("index.html", raw=raw, rows=rows, errors=errors, show_form=True, as_of=None, back=True)


if __name__ == "__main__":
    app.run(debug=True)
