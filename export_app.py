"""Genera app_preview.html: la app completa sin servidor (datos incrustados, lista guardada en el navegador).
Uso: python export_app.py app_preview.html
"""
import json
import sys
from datetime import datetime

from app import MAX_EVAL, analyze, app, photos, quotes_for, safe_risk
from screener.portfolio import load_my
from screener.universe import SECTORS_ES, load_universe

dst = sys.argv[1] if len(sys.argv) > 1 else "app_preview.html"
rows, ts = load_universe()
my = load_my()
extra = ["KO", "PG", "WMT", "JNJ", "MCK", "BRK.B", "CB", "DUK", "CAH", "LMT", "RTX", "GD", "NOC", "GE", "CAT", "DE", "HON", "ETN", "MAS", "HPQ", "SEIC", "ALL", "THG", "EG"]
an = analyze(list(dict.fromkeys(my + extra)))
static = {
    "universe": rows,
    "my": my,
    "quotes": {t: q for t, q in quotes_for(my).items()},
    "analysis": {r["ticker"]: r for r in an["results"]},
    "errors": {e["ticker"]: e["error"] for e in an["errors"]},
    "risk": {**an.get("risk", {}), **safe_risk(my)},
    "defaultAnalysis": my,
}
with app.test_request_context():
    from flask import render_template
    html = render_template("app.html", static_data=static, sectors_json=json.dumps(list(SECTORS_ES.values())), photos_json=photos(embed=True),
                           max_eval=MAX_EVAL, as_of=datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M"))
open(dst, "w").write(html)
print(f"Guardado {dst}: {len(rows)} acciones, {len(an['results'])} analizadas, {len(an['errors'])} sin analizar")
