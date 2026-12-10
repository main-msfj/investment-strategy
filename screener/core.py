"""Evaluación de un ticker con las tres estrategias."""
from __future__ import annotations

from .sec_data import SHARE_CLASS_FACTOR, annual_financials
from .strategies import buffett, final_verdict, graham, piotroski


def evaluate(ticker: str, price: float | None) -> dict:
    ticker = ticker.upper()
    name, d = annual_financials(ticker)
    eq_price = price * SHARE_CLASS_FACTOR.get(ticker, 1) if price else None
    g, b, p = graham(d, eq_price), buffett(d, eq_price), piotroski(d)
    return {"ticker": ticker, "name": name, "price": price, "graham": g, "buffett": b,
            "piotroski": p, "verdict": final_verdict(g, b, p), "last_year": max(d["net_income"] or [0])}


def evaluate_many(prices: dict[str, float | None]) -> tuple[list[dict], list[tuple[str, str]]]:
    rows, errors = [], []
    for t, price in prices.items():
        try:
            rows.append(evaluate(t, price))
        except Exception as e:  # ETF, IFRS, empresa nueva, sin datos...
            errors.append((t, str(e)))
    rows.sort(key=lambda r: (-r["buffett"].score, -r["piotroski"].score))
    return rows, errors
