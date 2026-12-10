"""Uso:
    python -m screener PG KO JNJ --price PG=174.5 --price KO=96.3
    python -m screener --file tickers.csv            # columnas: ticker,price
    python -m screener PG --detail                   # muestra cada chequeo
Opciones: --out resultados.csv  --md reporte.md
"""
from __future__ import annotations

import argparse
import csv
import sys

from .sec_data import SHARE_CLASS_FACTOR, annual_financials
from .strategies import buffett, final_verdict, graham, piotroski


def load_prices(args) -> tuple[list[str], dict[str, float]]:
    tickers = [t.upper() for t in args.tickers]
    prices: dict[str, float] = {}
    if args.file:
        with open(args.file, newline="") as f:
            for row in csv.DictReader(f):
                t = row["ticker"].strip().upper()
                tickers.append(t)
                if row.get("price"):
                    prices[t] = float(row["price"])
    for kv in args.price or []:
        t, v = kv.split("=")
        prices[t.upper()] = float(v)
    missing = [t for t in tickers if t not in prices]
    if missing:
        try:
            import yfinance as yf  # opcional
            for t in missing:
                hist = yf.Ticker(t.replace(".", "-")).history(period="5d")
                if not hist.empty:
                    prices[t] = float(hist["Close"].iloc[-1])
        except Exception:
            pass
    return list(dict.fromkeys(tickers)), prices


def evaluate(ticker: str, price: float | None) -> dict:
    name, d = annual_financials(ticker)
    eq_price = price * SHARE_CLASS_FACTOR.get(ticker, 1) if price else None
    g, b, p = graham(d, eq_price), buffett(d, eq_price), piotroski(d)
    return {"ticker": ticker, "name": name, "price": price, "graham": g, "buffett": b,
            "piotroski": p, "verdict": final_verdict(g, b, p), "last_year": max(d["net_income"] or [0])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="screener", description="Evaluador Buffett + Graham + Piotroski")
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--price", action="append", help="TICKER=precio")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--out", help="guardar CSV")
    ap.add_argument("--md", help="guardar reporte Markdown")
    args = ap.parse_args(argv)
    tickers, prices = load_prices(args)
    if not tickers:
        ap.print_help()
        return 1

    rows, errors = [], []
    for t in tickers:
        try:
            rows.append(evaluate(t, prices.get(t)))
        except Exception as e:  # ETF, IFRS, sin datos, etc.
            errors.append((t, str(e)))

    rows.sort(key=lambda r: (-r["buffett"].score, -r["piotroski"].score))
    hdr = f"{'Ticker':<7}{'Precio':>9}  {'Buffett':>7}  {'Graham':>7}  {'Piotr.':>6}  Veredicto"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        g, b, p = r["graham"], r["buffett"], r["piotroski"]
        price = f"{r['price']:.2f}" if r["price"] else "s/d"
        print(f"{r['ticker']:<7}{price:>9}  {b.score:>4}/100  {g.score:>3}/{g.max_score:<3}  {p.score:>4}/9  {r['verdict']}")
        if args.detail:
            for res in (b, g, p):
                print(f"    {res.strategy}: {res.verdict}")
                for c in res.checks:
                    mark = "✓" if c.passed else "✗" if c.passed is False else "–"
                    print(f"      {mark} {c.name}: {c.detail}")
            print()
    for t, e in errors:
        print(f"{t:<7} omitido: {e}", file=sys.stderr)

    if args.out:
        with open(args.out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ticker", "nombre", "precio", "buffett", "graham_pasa", "graham_reglas", "piotroski", "veredicto", "ultimo_año"])
            for r in rows:
                g = r["graham"]
                w.writerow([r["ticker"], r["name"], r["price"], r["buffett"].score, g.verdict,
                            f"{g.score}/{g.max_score}", r["piotroski"].score, r["verdict"], r["last_year"]])
    if args.md:
        with open(args.md, "w") as f:
            f.write("| Ticker | Empresa | Buffett | Graham | Piotroski | Veredicto |\n|---|---|---|---|---|---|\n")
            for r in rows:
                g = r["graham"]
                f.write(f"| {r['ticker']} | {r['name']} | {r['buffett'].score}/100 | {g.verdict} ({g.score}/{g.max_score}) "
                        f"| {r['piotroski'].score}/9 {r['piotroski'].verdict} | {r['verdict']} |\n")
            for r in rows:
                f.write(f"\n### {r['ticker']} — {r['name']}\n")
                for res in (r["buffett"], r["graham"], r["piotroski"]):
                    f.write(f"\n**{res.strategy}: {res.verdict}**\n\n")
                    for c in res.checks:
                        mark = "✓" if c.passed else "✗" if c.passed is False else "–"
                        f.write(f"- {mark} {c.name}: {c.detail}\n")
            if errors:
                f.write("\n### Omitidos\n\n" + "".join(f"- {t}: {e}\n" for t, e in errors))
    return 0


if __name__ == "__main__":
    sys.exit(main())
