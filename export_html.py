"""Genera un HTML estático con los resultados (para compartir sin servidor).
Uso: python export_html.py tickers.csv resultados.html "10 dic 2026"
"""
import sys

from app import app, default_raw, parse
from screener.core import evaluate_many

src = sys.argv[1] if len(sys.argv) > 1 else "tickers.csv"
dst = sys.argv[2] if len(sys.argv) > 2 else "resultados.html"
as_of = sys.argv[3] if len(sys.argv) > 3 else None

raw = open(src).read() if src != "tickers.csv" else default_raw()
rows, errors = evaluate_many(parse(raw))
with app.app_context():
    html = app.jinja_env.get_template("index.html").render(
        raw=raw, rows=rows, errors=errors, show_form=False, as_of=as_of)
open(dst, "w").write(html)
print(f"Guardado {dst} ({len(rows)} acciones, {len(errors)} omitidas)")
