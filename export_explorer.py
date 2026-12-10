"""Genera explorador.html estático (sin servidor) con el universo actual de Yahoo."""
import sys

from app import app, render_explorer
from screener.universe import load_universe

dst = sys.argv[1] if len(sys.argv) > 1 else "explorador.html"
rows, ts = load_universe()
with app.test_request_context():
    html = render_explorer(rows, ts, eval_url=None, refresh_url=None)
open(dst, "w").write(html)
print(f"Guardado {dst} ({len(rows)} acciones)")
